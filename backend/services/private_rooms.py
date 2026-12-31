"""Temporary member-to-member private rooms managed by Iris."""
import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import discord
from discord import app_commands
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

import config
from database import db
from services.casework import policy

logger = logging.getLogger(__name__)
PARIS = ZoneInfo('Europe/Paris')
MONTHLY_LIMIT = 3
PARTICIPANT_LIMIT = 4
ROOM_LIFETIME = timedelta(hours=24)
NONE = discord.AllowedMentions.none()


def now():
    return datetime.now(timezone.utc)


def month_key(guild_id, member_id, instant=None):
    local = (instant or now()).astimezone(PARIS)
    return f'{guild_id}:{member_id}:{local:%Y-%m}'


async def ensure_indexes():
    await db.member_private_rooms.create_index([('guild_id', 1), ('channel_id', 1)], unique=True, sparse=True)
    await db.member_private_rooms.create_index([('status', 1), ('expires_at', 1)])
    await db.member_private_rooms.create_index([('guild_id', 1), ('owner_id', 1), ('created_at', -1)])


async def reserve_monthly_slot(guild_id, owner_id, request_id):
    key = month_key(guild_id, owner_id)
    try:
        row = await db.member_private_monthly.find_one_and_update(
            {'_id': key, 'used': {'$lt': MONTHLY_LIMIT}},
            {'$inc': {'used': 1}, '$addToSet': {'request_ids': request_id},
             '$setOnInsert': {'guild_id': str(guild_id), 'owner_id': str(owner_id), 'month': key[-7:]}},
            upsert=True, return_document=ReturnDocument.AFTER,
        )
    except DuplicateKeyError:
        row = None
    if row is None:
        raise ValueError('Tu as déjà utilisé tes 3 salons privés pour ce mois-ci.')
    return key


async def release_monthly_slot(key, request_id):
    await db.member_private_monthly.update_one(
        {'_id': key, 'request_ids': request_id},
        {'$pull': {'request_ids': request_id}, '$inc': {'used': -1}},
    )


class PrivateRoomPanel(discord.ui.LayoutView):
    def __init__(self, room):
        super().__init__(timeout=None)
        owner_id = str(room['owner_id'])
        expires = room['expires_at']
        if isinstance(expires, str):
            expires = datetime.fromisoformat(expires)
        timestamp = int(expires.timestamp())
        guests = ', '.join(f'<@{member_id}>' for member_id in room.get('participant_ids', []) if member_id != owner_id)
        participants = f'<@{owner_id}>' + (f', {guests}' if guests else '')
        box = discord.ui.Container(
            discord.ui.TextDisplay('## 🔒 Salon privé entre membres'),
            discord.ui.Separator(),
            discord.ui.TextDisplay(
                f'### 👥 Participants\n{participants}\n\n'
                'Cet espace est privé et temporaire. Le Staff conserve son accès pour la supervision.\n\n'
                f'### ⏳ Suppression automatique\nCe salon sera supprimé <t:{timestamp}:R> (<t:{timestamp}:F>).'
            ),
            accent_colour=0x78618C,
        )
        picker = discord.ui.UserSelect(
            placeholder=('Maximum de 4 membres atteint' if len(room.get('participant_ids', [])) >= PARTICIPANT_LIMIT
                         else 'Ajouter des membres à ce salon'),
            custom_id=f'iris:private:add:{room["channel_id"]}',
            min_values=1,
            max_values=max(1, min(PARTICIPANT_LIMIT, PARTICIPANT_LIMIT - len(room.get('participant_ids', [])))),
            disabled=len(room.get('participant_ids', [])) >= PARTICIPANT_LIMIT,
        )

        async def add_members(interaction):
            try:
                if str(interaction.guild_id) != str(room['guild_id']):
                    raise ValueError('Ce panneau ne peut être utilisé que sur le serveur configuré.')
                if str(interaction.channel_id) != str(room['channel_id']):
                    raise ValueError('Ce panneau appartient à un autre salon.')
                current = await db.member_private_rooms.find_one({
                    '_id': room['_id'], 'status': 'open', 'guild_id': str(interaction.guild_id),
                })
                if not current:
                    raise ValueError('Ce salon privé est fermé ou en cours de suppression.')
                expiration = current['expires_at']
                if isinstance(expiration, str):
                    expiration = datetime.fromisoformat(expiration)
                if expiration <= now():
                    raise ValueError('Ce salon privé a atteint son échéance de suppression.')
                if str(interaction.user.id) != str(current['owner_id']):
                    raise ValueError('Seule la personne qui a ouvert ce salon peut ajouter des membres.')
                channel = interaction.channel
                additions = []
                participant_ids = set(current.get('participant_ids', []))
                for selected in picker.values:
                    member = selected if isinstance(selected, discord.Member) else await interaction.guild.fetch_member(selected.id)
                    if member.bot or str(member.id) == str(current['owner_id']):
                        continue
                    if str(member.id) in participant_ids:
                        continue
                    if len(participant_ids) >= PARTICIPANT_LIMIT:
                        break
                    reserved = await db.member_private_rooms.update_one(
                        {'_id': current['_id'], 'status': 'open', 'expires_at': {'$gt': now()},
                         '$expr': {'$lt': [{'$size': '$participant_ids'}, PARTICIPANT_LIMIT]},
                         'participant_ids': {'$ne': str(member.id)}},
                        {'$addToSet': {'participant_ids': str(member.id)}},
                    )
                    if not reserved.modified_count:
                        current = await db.member_private_rooms.find_one({'_id': current['_id']})
                        if not current:
                            break
                        participant_ids = set(current.get('participant_ids', []))
                        break
                    try:
                        await channel.set_permissions(
                            member,
                            view_channel=True,
                            send_messages=True,
                            read_message_history=True,
                            attach_files=True,
                            reason='Iris : ajout à un salon privé entre membres',
                        )
                    except Exception:
                        await db.member_private_rooms.update_one(
                            {'_id': current['_id'], 'status': 'open'},
                            {'$pull': {'participant_ids': str(member.id)}},
                        )
                        raise
                    additions.append(str(member.id))
                    participant_ids.add(str(member.id))
                if additions:
                    current = await db.member_private_rooms.find_one({'_id': current['_id']})
                    refreshed = PrivateRoomPanel(current)
                    await interaction.message.edit(view=refreshed, allowed_mentions=NONE)
                    interaction.client.add_view(refreshed, message_id=interaction.message.id)
                await interaction.response.send_message(
                    ('Membres ajoutés au salon privé.' if len(participant_ids) < PARTICIPANT_LIMIT
                     else 'Membres ajoutés. La limite de 4 membres au total est atteinte.') if additions
                    else ('La limite de 4 membres au total est déjà atteinte.'
                          if len(participant_ids) >= PARTICIPANT_LIMIT else 'Aucun nouveau membre à ajouter.'),
                    ephemeral=True,
                    allowed_mentions=NONE,
                )
            except Exception as exc:
                text = str(exc) or 'Impossible d’ajouter ces membres.'
                if interaction.response.is_done():
                    await interaction.followup.send(text, ephemeral=True, allowed_mentions=NONE)
                else:
                    await interaction.response.send_message(text, ephemeral=True, allowed_mentions=NONE)

        picker.callback = add_members
        box.add_item(discord.ui.ActionRow(picker))
        self.add_item(box)


async def open_room(interaction):
    if not interaction.guild or str(interaction.guild_id) != str(config.DISCORD_GUILD_ID):
        await interaction.response.send_message('Cette commande est réservée au serveur configuré.', ephemeral=True)
        return
    if interaction.user.bot:
        await interaction.response.send_message('Un bot ne peut pas ouvrir de salon privé.', ephemeral=True)
        return

    await interaction.response.defer(ephemeral=True, thinking=True)
    request_id = str(interaction.id)
    guild_id = str(interaction.guild_id)
    owner_id = str(interaction.user.id)
    try:
        quota_id = await reserve_monthly_slot(guild_id, owner_id, request_id)
    except ValueError as exc:
        await interaction.followup.send(str(exc), ephemeral=True, allowed_mentions=NONE)
        return
    channel = None
    room_saved = False
    try:
        category_id = (os.getenv('CASEWORK_PRIVATE_CATEGORY_ID') or '').strip()
        category_id = category_id or '1081957994125860913'
        category = interaction.guild.get_channel(int(category_id))
        if not isinstance(category, discord.CategoryChannel):
            raise ValueError('La catégorie des salons privés n’est pas configurée dans Iris.')
        overwrites = {
            interaction.guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True, attach_files=True,
            ),
            interaction.guild.me: discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True, manage_channels=True,
            ),
        }
        staff_role_ids = {
            policy.admin_role(),
            str(config.DISCORD_RESPONSABLE_ROLE_ID or ''),
            str(config.DISCORD_STAFF_ROLE_ID or ''),
            str(config.DISCORD_HELPER_ROLE_ID or ''),
            str(config.DISCORD_HELPER_ROLE2_ID or ''),
        } - {''}
        if not staff_role_ids:
            raise ValueError('Les rôles d’accès du Staff ne sont pas configurés dans Iris.')
        for role_id in staff_role_ids:
            role = interaction.guild.get_role(int(role_id))
            if role is None:
                raise ValueError('Un rôle d’accès du Staff configuré est absent du serveur.')
            overwrites[role] = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                attach_files=True,
            )
        marker = f'iris-private:{request_id}'
        channel = await interaction.guild.create_text_channel(
            f'🔒・｜prive-{interaction.user.name[:60]}',
            category=category,
            overwrites=overwrites,
            topic=marker,
            reason=f'Iris : salon privé temporaire ouvert par {interaction.user}',
        )
        created = now()
        room = {
            '_id': request_id,
            'request_id': request_id,
            'guild_id': guild_id,
            'channel_id': str(channel.id),
            'category_id': str(category.id),
            'owner_id': owner_id,
            'participant_ids': [owner_id],
            'status': 'open',
            'created_at': created,
            'expires_at': created + ROOM_LIFETIME,
            'quota_month': quota_id[-7:],
        }
        await db.member_private_rooms.insert_one(room)
        room_saved = True
        panel = PrivateRoomPanel(room)
        sent = await channel.send(view=panel, allowed_mentions=NONE)
        await db.member_private_rooms.update_one({'_id': request_id}, {'$set': {'panel_message_id': str(sent.id)}})
        interaction.client.add_view(panel, message_id=sent.id)
        usage = await db.member_private_monthly.find_one({'_id': quota_id}) or {}
        remaining = max(0, MONTHLY_LIMIT - int(usage.get('used', 1)))
        await interaction.followup.send(
            f'✅ Ton salon privé est prêt : {channel.mention}\n'
            f'Il sera supprimé automatiquement dans 24 h. Il te reste {remaining} ouverture(s) ce mois-ci.',
            ephemeral=True,
            allowed_mentions=NONE,
        )
    except Exception:
        channel_removed = channel is None
        if channel is not None:
            try:
                await channel.delete(reason='Iris : annulation de la création du salon privé')
                channel_removed = True
            except Exception:
                logger.exception('Impossible de supprimer le salon privé après un échec de création (%s).', channel.id)
        if channel_removed:
            if room_saved:
                await db.member_private_rooms.update_one({'_id': request_id}, {'$set': {'status': 'creation_failed', 'failed_at': now()}})
            await release_monthly_slot(quota_id, request_id)
        elif room_saved:
            logger.error('Le salon privé %s reste actif après un échec ; il est conservé dans Iris pour expiration.', channel.id)
        logger.exception('Création du salon privé impossible pour le membre %s.', owner_id)
        await interaction.followup.send(
            'La création du salon privé a échoué. Si un salon a été créé malgré tout, il reste suivi par Iris et sera supprimé automatiquement.',
            ephemeral=True,
            allowed_mentions=NONE,
        )


async def install(client, tree, scope):
    await ensure_indexes()
    if tree.get_command('privé', guild=scope) is None:
        tree.add_command(app_commands.Command(
            name='privé',
            description='Ouvrir un salon privé temporaire entre membres',
            callback=app_commands.guild_only()(open_room),
        ), guild=scope)
    async for room in db.member_private_rooms.find({'guild_id': str(config.DISCORD_GUILD_ID), 'status': 'open'}):
        if room.get('panel_message_id'):
            client.add_view(PrivateRoomPanel(room), message_id=int(room['panel_message_id']))


async def expire_rooms(client):
    current = now()
    async for room in db.member_private_rooms.find(
        {'status': 'open', 'expires_at': {'$lte': current}}
    ).limit(50):
        try:
            guild = client.get_guild(int(room['guild_id']))
            channel = guild.get_channel(int(room['channel_id'])) if guild else None
            if guild and channel is None:
                channel = await guild.fetch_channel(int(room['channel_id']))
            if channel:
                await channel.delete(reason='Iris : expiration automatique après 24 heures')
            await db.member_private_rooms.update_one(
                {'_id': room['_id'], 'status': 'open'},
                {'$set': {'status': 'expired', 'expired_at': current}},
            )
        except discord.NotFound:
            await db.member_private_rooms.update_one(
                {'_id': room['_id'], 'status': 'open'},
                {'$set': {'status': 'expired', 'expired_at': current}},
            )
        except Exception:
            logger.exception('Expiration du salon privé impossible (%s).', room.get('channel_id'))


async def run(client, stop):
    await ensure_indexes()
    while not stop.is_set():
        try:
            if client.is_ready():
                await expire_rooms(client)
        except Exception:
            logger.exception('Vérification des salons privés impossible.')
        try:
            await asyncio.wait_for(stop.wait(), timeout=30)
        except asyncio.TimeoutError:
            pass
