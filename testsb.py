# python · goated_sb.py · Python 3.10+ · discord.py-self · Discord user account

import asyncio
import os
import re
import time
from aiohttp import web
from collections import deque
from datetime import datetime, timedelta, timezone
from collections import defaultdict, deque
import discord

# ── CONFIG ───────────────────────────────────────────────────────────────────
TOKEN = os.getenv("DISCORD_TOKEN", "").strip() or "TOKEN_HERE"
PREFIX = "."
BOT_NAME = "GOATED SB"   
VERSION = "1.1"
SNIPE_MAX = 10

# ── STATE ────────────────────────────────────────────────────────────────────
snipe_cache: dict[int, deque] = defaultdict(lambda: deque(maxlen=SNIPE_MAX))
edit_cache: dict[int, deque] = defaultdict(lambda: deque(maxlen=SNIPE_MAX))
client = discord.Client(self_bot=True)
START_TS = time.time()
active_tasks: dict[str, asyncio.Task] = {}  # name -> Task

MENTION_RE = re.compile(r"<@!?(\d+)>")
ROLE_RE = re.compile(r"<@&(\d+)>")


# ── HELPERS ──────────────────────────────────────────────────────────────────
def is_self(msg: discord.Message) -> bool:
    return client.user is not None and msg.author.id == client.user.id


def safe_int(s):
    try:
        return int(s)
    except (TypeError, ValueError):
        return None


def safe_float(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def arg_id(args: list[str], idx: int = 0):
    if len(args) <= idx:
        return None
    m = MENTION_RE.search(args[idx])
    if m:
        return int(m.group(1))
    if args[idx].isdigit():
        return int(args[idx])
    return None


def parse_role_id(raw: str):
    m = ROLE_RE.search(raw)
    if m:
        return int(m.group(1))
    return safe_int(raw)


def human_uptime() -> str:
    total = int(time.time() - START_TS)
    d, total = divmod(total, 86400)
    h, total = divmod(total, 3600)
    m, s = divmod(total, 60)
    parts = []
    if d: parts.append(f"{d}d")
    if h or d: parts.append(f"{h}h")
    if m or h or d: parts.append(f"{m}m")
    parts.append(f"{s}s")
    return " ".join(parts)


async def reply(msg: discord.Message, text: str, delete_cmd: bool = True):
    if delete_cmd:
        try:
            await msg.delete()
        except Exception:
            pass
    try:
        return await msg.channel.send(f"```\n{text}\n```")
    except Exception as e:
        print(f"[goated] send failed: {e}")
        return None
    
    
async def health(request):
    return web.Response(text="ok")

async def start_web():
    app = web.Application()
    app.router.add_get("/", health)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 3000))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    print(f"[goated] health server on {port}")


async def fetch_channel_safe(channel_id: int):
    ch = client.get_channel(channel_id)
    if ch:
        return ch
    try:
        return await client.fetch_channel(channel_id)
    except Exception:
        return None


async def fetch_message_safe(channel, message_id: int):
    try:
        return await channel.fetch_message(message_id)
    except Exception:
        return None
    
async def safe_send(channel, content: str, retries: int = 3):
    """Send a message with 429 rate-limit handling."""
    for attempt in range(retries):
        try:
            return await channel.send(content)
        except discord.HTTPException as e:
            if e.status == 429:
                retry_after = getattr(e, "retry_after", None)
                if retry_after is None:
                    # fallback: try to read from response text if available
                    try:
                        retry_after = float(e.response.headers.get("Retry-After", 1))
                    except Exception:
                        retry_after = 1.0
                wait = float(retry_after) + 0.25
                print(f"[goated] rate limited, sleeping {wait:.2f}s (attempt {attempt+1}/{retries})")
                await asyncio.sleep(wait)
                continue
            raise
    return None


# ── BANNER / HELP ────────────────────────────────────────────────────────────
HELP_TEXT = f"""╔══════════════════════════════════════════╗
║  {BOT_NAME}  v{VERSION}  ·  prefix {PREFIX}
╠══════════════════════════════════════════╣
║ CORE
║  {PREFIX}help                 this menu
║  {PREFIX}ping                 latency
║  {PREFIX}uptime               runtime
║  {PREFIX}goated                banner
║
║ MESSAGES
║  {PREFIX}say <text>           send message
║  {PREFIX}edit <id> <text>     edit own message
║  {PREFIX}del <id>             delete message
║  {PREFIX}purge <n>            delete own last n msgs
║  {PREFIX}react <emoji> [id]   react to message
║  {PREFIX}snipe                last deleted message
║  {PREFIX}spam <cid> <delay> <text>  infinite spam (bg)
║  {PREFIX}stop spam            stop spam loop
║  {PREFIX}stopall              stop all loops
║  {PREFIX}snipe [n]            last n deleted msgs (this channel)
║  {PREFIX}editsnipe            last edited msg (this channel)
║  {PREFIX}clearsnipe           clear snipe caches (this channel)
║
║
║ PRESENCE
║  {PREFIX}nick <name>          change guild nick
║  {PREFIX}status <text>        playing status
║  {PREFIX}stream <text>        streaming status
║  {PREFIX}stopstatus           clear presence
║  {PREFIX}typing               trigger typing
║
║ LOOKUP
║  {PREFIX}userinfo [uid/@]     user details
║  {PREFIX}avatar [uid/@]       avatar url
║  {PREFIX}serverinfo           guild details
║
║ MODERATION  (guild only)
║  {PREFIX}kick <uid/@> [reason]
║  {PREFIX}ban <uid/@> [reason]
║  {PREFIX}unban <uid>
║  {PREFIX}timeout <uid/@> <sec>
║
║ ROLES / CHANNELS
║  {PREFIX}roles                list roles
║  {PREFIX}role add <uid/@> <role_id>
║  {PREFIX}role remove <uid/@> <role_id>
║  {PREFIX}newrole <name>
║  {PREFIX}delrole <role_id>
║  {PREFIX}newchan <name>
║  {PREFIX}delchan <cid>
║
║ VOICE
║  {PREFIX}joinvc <cid>         join voice channel
║  {PREFIX}leavevc              leave voice
╚══════════════════════════════════════════╝"""


# ── EVENTS ───────────────────────────────────────────────────────────────────
@client.event
async def on_ready():
    asyncio.create_task(start_web())
    print(f"[goated] online as {client.user} ({client.user.id})")
    print(f"[goated] prefix={PREFIX!r} version={VERSION}")
    try:
        await client.change_presence(activity=discord.Game(name=f"{BOT_NAME} v{VERSION}"))
    except Exception:
        pass



@client.event
async def on_message_delete(message: discord.Message):
    if is_self(message):
        return
    snipe_cache[message.channel.id].append({
        "author": str(message.author),
        "author_id": message.author.id,
        "content": message.content or "[attachment]",
        "channel": getattr(message.channel, "name", str(message.channel.id)),
        "time": datetime.now(timezone.utc).strftime("%H:%M:%S"),
    })


@client.event
async def on_message_edit(before: discord.Message, after: discord.Message):
    if is_self(before) or before.content == after.content:
        return
    edit_cache[before.channel.id].append({
        "author": str(before.author),
        "author_id": before.author.id,
        "before": before.content or "[attachment]",
        "after": after.content or "[attachment]",
        "channel": getattr(before.channel, "name", str(before.channel.id)),
        "time": datetime.now(timezone.utc).strftime("%H:%M:%S"),
    })


@client.event
async def on_message(message: discord.Message):
    if not is_self(message):
        return
    if not message.content.startswith(PREFIX):
        return

    body = message.content[len(PREFIX):].strip()
    if not body:
        return
    parts = body.split()
    cmd = parts[0].lower()
    args = parts[1:]

    try:
        await dispatch(message, cmd, args)
    except Exception as e:
        print(f"[goated] command {cmd} failed: {type(e).__name__}: {e}")
        await reply(message, f"error: {e}")


# ── COMMAND ROUTER ───────────────────────────────────────────────────────────
async def dispatch(msg: discord.Message, cmd: str, args: list[str]):
    channel = msg.channel

    # ── CORE ──
    if cmd == "help":
        await reply(msg, HELP_TEXT)
        return

    if cmd == "ping":
        await reply(msg, f"pong {round(client.latency * 1000)}ms")
        return

    if cmd == "uptime":
        await reply(msg, f"uptime {human_uptime()}")
        return

    if cmd == "goated":
        await reply(msg, f"""{BOT_NAME} v{VERSION}
prefix   : {PREFIX}
uptime   : {human_uptime()}
latency  : {round(client.latency * 1000)}ms
account  : {client.user}""")
        return

    # ── MESSAGES ──
    if cmd == "say":
        text = " ".join(args)
        if not text:
            await reply(msg, "usage: .say <text>")
            return
        try:
            await msg.delete()
        except Exception:
            pass
        await channel.send(text)
        return

    if cmd == "spam":
        # usage: .spam <cid> <delay_seconds> <text>
        if len(args) < 3:
            await reply(msg, "usage: .spam <cid> <delay> <text>")
            return
        cid = safe_int(args[0])
        delay = safe_float(args[1])
        text = " ".join(args[2:])
        if not cid or delay is None or delay < 0 or not text:
            await reply(msg, "usage: .spam <cid> <delay> <text>")
            return

        target_channel = await fetch_channel_safe(cid)
        if not target_channel:
            await reply(msg, "channel not found")
            return

        # stop existing spam if running
        old = active_tasks.get("spam")
        if old and not old.done():
            old.cancel()

        async def spam_loop():
            try:
                while True:
                    await safe_send(target_channel, text)
                    await asyncio.sleep(delay)
            except asyncio.CancelledError:
                print("[goated] spam loop cancelled")
                raise

        task = asyncio.create_task(spam_loop())
        active_tasks["spam"] = task
        await reply(msg, f"spam started in {cid} every {delay}s")
        return

    if cmd == "stop":
        sub = args[0].lower() if args else ""
        if sub == "spam":
            task = active_tasks.get("spam")
            if task and not task.done():
                task.cancel()
                await reply(msg, "spam stopped")
            else:
                await reply(msg, "no spam running")
            return
        await reply(msg, "usage: .stop spam")
        return

    if cmd == "stopall":
        stopped = 0
        for name, task in list(active_tasks.items()):
            if task and not task.done():
                task.cancel()
                stopped += 1
        active_tasks.clear()
        await reply(msg, f"stopped {stopped} loop(s)")
        return

    if cmd == "edit" and args:
        mid = safe_int(args[0])
        text = " ".join(args[1:])
        if not mid or not text:
            await reply(msg, "usage: .edit <msg_id> <text>")
            return
        target = await fetch_message_safe(channel, mid)
        if not target or target.author.id != client.user.id:
            await reply(msg, "message not found or not yours")
            return
        await target.edit(content=text)
        await reply(msg, f"edited {mid}")
        return

    if cmd == "del" and args:
        mid = safe_int(args[0])
        if not mid:
            await reply(msg, "usage: .del <msg_id>")
            return
        target = await fetch_message_safe(channel, mid)
        if not target:
            await reply(msg, "message not found")
            return
        await target.delete()
        await reply(msg, f"deleted {mid}")
        return

    if cmd == "purge":
        n = safe_int(args[0]) if args else None
        n = n or 10
        n = max(1, min(n, 100))
        deleted = 0
        async for m in channel.history(limit=n * 3):
            if m.author.id == client.user.id:
                try:
                    await m.delete()
                    deleted += 1
                except Exception:
                    pass
                if deleted >= n:
                    break
            await asyncio.sleep(0.2)
        await reply(msg, f"purged {deleted}")
        return

    if cmd == "react" and args:
        emoji = args[0]
        mid = safe_int(args[1]) if len(args) > 1 else None
        if mid:
            target = await fetch_message_safe(channel, mid)
        else:
            target = None
            async for m in channel.history(limit=5):
                if m.id != msg.id:
                    target = m
                    break
        if not target:
            await reply(msg, "message not found")
            return
        try:
            await target.add_reaction(emoji)
        except Exception as e:
            await reply(msg, f"react failed: {e}")
            return
        await reply(msg, f"reacted {emoji}")
        return

    if cmd == "snipe":
        cache = snipe_cache[channel.id]
        if not cache:
            await reply(msg, "snipe cache empty")
            return
        n = safe_int(args[0]) if args else 1
        n = max(1, min(n or 1, len(cache)))
        entries = list(cache)[-n:]
        lines = [
            f"{s['author']} ({s['author_id']}) #{s['channel']} · {s['time']}\n{s['content']}"
            for s in reversed(entries)
        ]
        await reply(msg, "\n---\n".join(lines))
        return

    if cmd == "editsnipe":
        cache = edit_cache[channel.id]
        if not cache:
            await reply(msg, "edit snipe cache empty")
            return
        s = cache[-1]
        await reply(msg, f"""{s['author']} ({s['author_id']})
#{s['channel']} · {s['time']}
before: {s['before']}
after : {s['after']}""")
        return

    if cmd == "clearsnipe":
        snipe_cache[channel.id].clear()
        edit_cache[channel.id].clear()
        await reply(msg, "snipe caches cleared")
        return

    # ── PRESENCE ──
    if cmd == "nick":
        name = " ".join(args)
        if not msg.guild:
            await reply(msg, "guild only")
            return
        try:
            await msg.guild.me.edit(nick=name or None)
            await reply(msg, f"nick set: {name or '(cleared)'}")
        except Exception as e:
            await reply(msg, f"nick failed: {e}")
        return

    if cmd == "status":
        text = " ".join(args) or BOT_NAME
        await client.change_presence(activity=discord.Game(name=text))
        await reply(msg, f"status: {text}")
        return

    if cmd == "stream":
        text = " ".join(args) or BOT_NAME
        await client.change_presence(
            activity=discord.Streaming(name=text, url="https://twitch.tv/goated")
        )
        await reply(msg, f"streaming: {text}")
        return

    if cmd == "stopstatus":
        await client.change_presence(activity=None)
        await reply(msg, "presence cleared")
        return

    if cmd == "typing":
        try:
            async with channel.typing():
                await asyncio.sleep(3)
        except Exception:
            pass
        return

    # ── LOOKUP ──
    if cmd == "userinfo":
        uid = arg_id(args) if args else None
        if uid:
            try:
                user = await client.fetch_user(uid)
            except Exception:
                await reply(msg, "user not found")
                return
        else:
            user = msg.author
        member = msg.guild.get_member(user.id) if msg.guild else None
        lines = [
            f"user      : {user}",
            f"id        : {user.id}",
            f"display   : {getattr(user, 'display_name', user.name)}",
            f"bot       : {user.bot}",
            f"created   : {user.created_at.strftime('%Y-%m-%d %H:%M UTC')}",
        ]
        if member and member.joined_at:
            lines.append(f"joined    : {member.joined_at.strftime('%Y-%m-%d %H:%M UTC')}")
        await reply(msg, "\n".join(lines))
        return

    if cmd == "avatar":
        uid = arg_id(args) if args else None
        if uid:
            try:
                user = await client.fetch_user(uid)
            except Exception:
                await reply(msg, "user not found")
                return
        else:
            user = msg.author
        url = user.display_avatar.url
        await reply(msg, url)
        return

    if cmd == "serverinfo":
        if not msg.guild:
            await reply(msg, "guild only")
            return
        g = msg.guild
        await reply(msg, f"""name     : {g.name}
id       : {g.id}
owner    : {g.owner} ({getattr(g.owner, 'id', '?')})
members  : {g.member_count}
channels : {len(g.channels)}
roles    : {len(g.roles)}
created  : {g.created_at.strftime('%Y-%m-%d %H:%M UTC')}""")
        return

    # ── MODERATION ──
    if cmd in ("kick", "ban", "unban", "timeout"):
        if not msg.guild:
            await reply(msg, "guild only")
            return
        uid = arg_id(args)
        if not uid:
            await reply(msg, f"usage: .{cmd} <uid/@>")
            return

        if cmd == "kick":
            member = msg.guild.get_member(uid) or await msg.guild.fetch_member(uid)
            reason = " ".join(args[1:]) or None
            await member.kick(reason=reason)
            await reply(msg, f"kicked {uid}")
            return

        if cmd == "ban":
            reason = " ".join(args[1:]) or None
            await msg.guild.ban(discord.Object(id=uid), reason=reason)
            await reply(msg, f"banned {uid}")
            return

        if cmd == "unban":
            await msg.guild.unban(discord.Object(id=uid))
            await reply(msg, f"unbanned {uid}")
            return

        if cmd == "timeout":
            seconds = safe_int(args[1]) if len(args) > 1 else None
            if not seconds or seconds < 1:
                await reply(msg, "usage: .timeout <uid/@> <seconds>")
                return
            seconds = min(seconds, 2419200)
            member = msg.guild.get_member(uid) or await msg.guild.fetch_member(uid)
            until = datetime.now(timezone.utc) + timedelta(seconds=seconds)
            try:
                await member.timeout(until)
            except AttributeError:
                await member.edit(communication_disabled_until=until)
            await reply(msg, f"timeout {uid} for {seconds}s")
            return

    # ── ROLES / CHANNELS ──
    if cmd == "roles":
        if not msg.guild:
            await reply(msg, "guild only")
            return
        lines = [f"{r.id}  {r.name}" for r in msg.guild.roles[:40]]
        await reply(msg, "\n".join(lines) or "no roles")
        return

    if cmd == "role" and len(args) >= 3:
        if not msg.guild:
            await reply(msg, "guild only")
            return
        action = args[0].lower()
        uid = arg_id([args[1]])
        rid = parse_role_id(args[2])
        if not uid or not rid:
            await reply(msg, "usage: .role add|remove <uid/@> <role_id>")
            return
        try:
            member = msg.guild.get_member(uid) or await msg.guild.fetch_member(uid)
            role = msg.guild.get_role(rid) or discord.Object(id=rid)
            if action == "add":
                await member.add_roles(role)
                await reply(msg, f"added role {rid} -> {uid}")
            elif action == "remove":
                await member.remove_roles(role)
                await reply(msg, f"removed role {rid} <- {uid}")
            else:
                await reply(msg, "usage: .role add|remove <uid/@> <role_id>")
        except Exception as e:
            await reply(msg, f"role failed: {e}")
        return

    if cmd == "newrole":
        if not msg.guild:
            await reply(msg, "guild only")
            return
        name = " ".join(args) or "new role"
        role = await msg.guild.create_role(name=name)
        await reply(msg, f"role {role.name} -> {role.id}")
        return

    if cmd == "delrole" and args:
        if not msg.guild:
            await reply(msg, "guild only")
            return
        rid = safe_int(args[0])
        if not rid:
            await reply(msg, "usage: .delrole <role_id>")
            return
        role = msg.guild.get_role(rid)
        if not role:
            await reply(msg, "role not found")
            return
        await role.delete()
        await reply(msg, f"deleted role {rid}")
        return

    if cmd == "newchan":
        if not msg.guild:
            await reply(msg, "guild only")
            return
        name = "-".join(args) or "new-channel"
        ch = await msg.guild.create_text_channel(name=name)
        await reply(msg, f"channel {ch.name} -> {ch.id}")
        return

    if cmd == "delchan" and args:
        if not msg.guild:
            await reply(msg, "guild only")
            return
        cid = safe_int(args[0])
        if not cid:
            await reply(msg, "usage: .delchan <channel_id>")
            return
        ch = msg.guild.get_channel(cid)
        if not ch:
            await reply(msg, "channel not found")
            return
        await ch.delete()
        await reply(msg, f"deleted channel {cid}")
        return

    # ── VOICE ──
    if cmd == "joinvc" and args:
        if not msg.guild:
            await reply(msg, "guild only")
            return
        cid = safe_int(args[0])
        if not cid:
            await reply(msg, "usage: .joinvc <channel_id>")
            return
        vc = msg.guild.get_channel(cid)
        if not vc or not isinstance(vc, discord.VoiceChannel):
            await reply(msg, "voice channel not found")
            return
        try:
            if msg.guild.voice_client:
                await msg.guild.voice_client.disconnect()
            await vc.connect()
            await reply(msg, f"joined {vc.name}")
        except Exception as e:
            await reply(msg, f"voice failed: {e}")
        return

    if cmd == "leavevc":
        if msg.guild and msg.guild.voice_client:
            await msg.guild.voice_client.disconnect()
            await reply(msg, "left voice")
        else:
            await reply(msg, "not in voice")
        return

    await reply(msg, f"unknown command '{cmd}' — try .help")


# ── RUN ──────────────────────────────────────────────────────────────────────
def main():
    if not TOKEN or TOKEN == "PASTE_TOKEN_HERE":
        print("[goated] DISCORD_TOKEN env var or TOKEN constant not set")
        raise SystemExit(1)
    try:
        client.run(TOKEN)
    except discord.errors.ConnectionClosed as e:
        if getattr(e, "code", None) == 4004:
            print("[goated] 4004 auth failed — token invalid or client identity mismatch")
        else:
            print(f"[goated] connection closed: {e}")
        raise SystemExit(1)
    except discord.LoginFailure:
        print("[goated] invalid token")
        raise SystemExit(1)
    except KeyboardInterrupt:
        print("[goated] stopped")


if __name__ == "__main__":
    main()