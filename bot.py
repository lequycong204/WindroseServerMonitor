import os
import platform
import socket
import subprocess
import asyncio
from datetime import datetime, timedelta

import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
CHANNEL_ID = int(os.getenv("CHANNEL_ID", "0"))

SERVER_NAME = os.getenv("SERVER_NAME", "Windrose Server")
SERVER_HOST = os.getenv("SERVER_HOST", "127.0.0.1")
SERVER_PORT = int(os.getenv("SERVER_PORT", "7777"))
MAX_PLAYERS = os.getenv("MAX_PLAYERS", "10")

CHECK_INTERVAL = int(os.getenv("CHECK_INTERVAL", "120"))
CHECK_METHOD = os.getenv("CHECK_METHOD", "ping").lower()

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

last_status = None


def is_server_online():
    if CHECK_METHOD == "tcp":
        try:
            with socket.create_connection((SERVER_HOST, SERVER_PORT), timeout=5):
                return True
        except Exception:
            return False

    command = ["ping", "-n" if platform.system() == "Windows" else "-c", "1", SERVER_HOST]
    result = subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
    return result.returncode == 0


def get_next_restart():
    now = datetime.now()

    restart_times = [
        now.replace(hour=0, minute=0, second=0, microsecond=0),
        now.replace(hour=12, minute=0, second=0, microsecond=0),
        (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0),
    ]

    future = [t for t in restart_times if t > now]
    next_restart = min(future)

    delta = next_restart - now
    hours = delta.seconds // 3600
    minutes = (delta.seconds % 3600) // 60

    label = next_restart.strftime("%I:%M %p").lstrip("0")
    return label, hours, minutes


def make_status_embed(online: bool):
    restart_time, hours, minutes = get_next_restart()

    color = discord.Color.green() if online else discord.Color.red()
    status_text = "🟢 ONLINE" if online else "🔴 OFFLINE / RESTARTING"

    embed = discord.Embed(
        title=f"{SERVER_NAME} Status",
        description=status_text,
        color=color,
        timestamp=datetime.now()
    )

    embed.add_field(name="🌐 Host", value=f"`{SERVER_NAME}:`", inline=True)
    embed.add_field(name="👥 Players", value=f"`?/{MAX_PLAYERS}`", inline=True)
    embed.add_field(name="🔁 Next Restart", value=f"`{restart_time}`", inline=True)
    embed.add_field(name="⏳ Time Left", value=f"`{hours}h {minutes}m`", inline=True)

    embed.set_footer(text="Windrose Monitor")
    return embed


async def monitor_loop():
    global last_status

    await bot.wait_until_ready()

    channel = bot.get_channel(CHANNEL_ID)
    if channel is None:
        print("Không tìm thấy CHANNEL_ID")
        return

    while not bot.is_closed():
        online = is_server_online()
        status = "online" if online else "offline"

        if status != last_status:
            embed = make_status_embed(online)

            if online:
                embed.title = f"🟢 {SERVER_NAME} Online"
            else:
                embed.title = f"🔴 {SERVER_NAME} Offline"

            await channel.send(embed=embed)
            last_status = status

        await asyncio.sleep(CHECK_INTERVAL)


@bot.event
async def on_ready():
    print(f"Bot logged in as {bot.user}")

    try:
        synced = await bot.tree.sync()
        print(f"Slash commands synced: {len(synced)}")
    except Exception as e:
        print("Sync error:", e)

    bot.loop.create_task(monitor_loop())


@bot.tree.command(name="status", description="Xem trạng thái server hiện tại")
async def status(interaction: discord.Interaction):
    online = is_server_online()
    embed = make_status_embed(online)
    await interaction.response.send_message(embed=embed)


bot.run(TOKEN)