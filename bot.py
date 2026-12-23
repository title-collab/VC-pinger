from datetime import datetime

import discord
from discord.ext import commands, tasks

TOKEN = "your_token_here"
GENERAL_CHANNEL_ID = 123456789012345678  # the channel ID to post in

UPDATE_INTERVAL_SECONDS = 10  # how often the live message refreshes

# ---------------------------------------------------------------------------
# CUSTOMIZE THE MESSAGE HERE - edit these, nothing below needs to change.

HEADER_LIVE = "# VC is going on RIGHT NOW ! 🟢"
HEADER_OFF = "# (OFF AIR) 🔴"

MESSAGE_TEMPLATE = """{header}

## channel : {channel}
Members : {member_count}
```
{member_list}
```
up time : {uptime}
start : {start}

||@everyone||"""

MEMBER_LINE_FORMAT = "{number}.{name}"   
EMPTY_MEMBER_LIST = "-"                
UPTIME_FORMAT = "{h:02}h {m:02}min"       
START_FORMAT = "%H:%M    |    %d/%m/%Y"   

# ---------------------------------------------------------------------------

intents = discord.Intents.default()
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents)

# Session state - all None when no VC session is currently tracked.
active_message: discord.Message | None = None
active_channel: discord.VoiceChannel | None = None
start_time: datetime | None = None


def find_active_channel(guild: discord.Guild) -> discord.VoiceChannel | None:
    """The voice channel with the most people in it right now, or None."""
    occupied = [vc for vc in guild.voice_channels if len(vc.members) > 0]
    if not occupied:
        return None
    occupied.sort(key=lambda vc: len(vc.members), reverse=True)
    return occupied[0]


def render_member_list(members) -> str:
    if not members:
        return EMPTY_MEMBER_LIST
    return "\n".join(
        MEMBER_LINE_FORMAT.format(number=i + 1, name=m.display_name)
        for i, m in enumerate(members)
    )


def render_status(ended: bool = False) -> str:
    members = active_channel.members if active_channel else []
    elapsed = datetime.now() - start_time
    total_minutes = int(elapsed.total_seconds() // 60)
    hours, minutes = divmod(total_minutes, 60)

    return MESSAGE_TEMPLATE.format(
        header=HEADER_OFF if ended else HEADER_LIVE,
        channel=active_channel.name if active_channel else "-",
        member_count=len(members),
        member_list=render_member_list(members),
        uptime=UPTIME_FORMAT.format(h=hours, m=minutes),
        start=start_time.strftime(START_FORMAT),
    )


async def refresh_message(ended: bool = False):
    global active_message
    if active_message is None:
        return
    try:
        await active_message.edit(
            content=render_status(ended=ended),
            allowed_mentions=discord.AllowedMentions(everyone=True),
        )
    except discord.NotFound:
        active_message = None


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")
    if not update_loop.is_running():
        update_loop.start()


@tasks.loop(seconds=UPDATE_INTERVAL_SECONDS)
async def update_loop():
    await refresh_message()


@bot.event
async def on_voice_state_update(member, before, after):
    global active_message, active_channel, start_time

    if before.channel == after.channel:
        return 

    guild = member.guild
    new_active_channel = find_active_channel(guild)

    if new_active_channel is None:
        if active_message is not None:
            await refresh_message(ended=True)
        active_message = None
        active_channel = None
        start_time = None
        return

    if active_message is None:
        active_channel = new_active_channel
        start_time = datetime.now()
        channel = guild.get_channel(GENERAL_CHANNEL_ID)
        if channel:
            active_message = await channel.send(
                render_status(),
                allowed_mentions=discord.AllowedMentions(everyone=True),
            )
    else:
        active_channel = new_active_channel
        await refresh_message()


if __name__ == "__main__":
    bot.run(TOKEN)
