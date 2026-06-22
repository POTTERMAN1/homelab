"""
main.py — Discord bot entrypoint.
"""

import asyncio
import logging
import os
import sys

import discord
from discord.ext import bridge, commands

from db import init_db

TOKEN = os.environ["DISCORD_BOT_TOKEN"]
GUILD_ID = int(os.environ["DISCORD_GUILD_ID"])

logging.basicConfig(
    stream=sys.stdout,
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("bot")

intents = discord.Intents.default()
intents.message_content = True

COGS = ["cogs.steam"]


class PottermanBot(bridge.Bot):
    def __init__(self) -> None:
        super().__init__(
            command_prefix="!",
            intents=intents,
        )
        self.guild_id = GUILD_ID

    async def setup_hook(self) -> None:
        await init_db()
        logger.info("Database initialised")

        for cog in COGS:
            await self.load_extension(cog)
            logger.info("Loaded cog: %s", cog)

        guild = discord.Object(id=self.guild_id)
        self.tree.copy_global_to(guild=guild)
        synced = await self.tree.sync(guild=guild)
        logger.info(
            "Synced %d slash command(s) to guild %d", len(synced), self.guild_id
        )

    async def on_ready(self) -> None:
        logger.info("Logged in as %s (ID: %s)", self.user, self.user.id)


async def main() -> None:
    async with PottermanBot() as bot:
        await bot.start(TOKEN)


asyncio.run(main())
