"""
cogs/steam.py — Steam patch notes cog.

Polls Steam RSS feeds for tracked games every 15 minutes and posts
new entries to the configured channel.

Input resolution for /steam add:
  - Numeric string       → AppID directly
  - store.steampowered.com URL → AppID extracted from URL
  - Anything else        → Steam suggest API search → user picks from top 3
"""

import asyncio
import logging
import re
from datetime import datetime
from xml.etree import ElementTree

import aiohttp
import discord
from discord.ext import commands, tasks

import db

logger = logging.getLogger("cogs.steam")

STEAM_RSS_URL = "https://store.steampowered.com/feeds/news/app/{appid}/"
STEAM_SUGGEST_URL = (
    "https://store.steampowered.com/search/suggest?term={term}&f=games&cc=US&l=english"
)
STEAM_APP_URL = "https://store.steampowered.com/app/{appid}/"
STEAM_URL_RE = re.compile(r"store\.steampowered\.com/app/(\d+)")

POLL_INTERVAL_MINUTES = 15


# ---------------------------------------------------------------------------
# Steam API helpers
# ---------------------------------------------------------------------------


async def resolve_appid(query: str) -> list[dict]:
    """
    Resolve a user-supplied query to a list of candidate dicts:
        [{"appid": "...", "name": "...", "logo": "..."}]

    Returns a list so the caller can present choices when a name search
    returns multiple results.
    """
    query = query.strip()

    # Numeric → direct AppID, no search needed
    if query.isdigit():
        name = await fetch_game_name(query)
        if name:
            return [{"appid": query, "name": name}]
        return []

    # Steam store URL → extract AppID
    match = STEAM_URL_RE.search(query)
    if match:
        appid = match.group(1)
        name = await fetch_game_name(appid)
        if name:
            return [{"appid": appid, "name": name}]
        return []

    # Name search via Steam suggest API
    url = STEAM_SUGGEST_URL.format(term=aiohttp.helpers.quote(query))
    async with aiohttp.ClientSession() as session:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            if resp.status != 200:
                return []
            data = await resp.json(content_type=None)

    results = []
    for item in data[:3]:  # Top 3 results
        results.append(
            {
                "appid": str(item["id"]),
                "name": item["name"],
            }
        )
    return results


async def fetch_game_name(appid: str) -> str | None:
    """Fetch the canonical game name from the Steam store API."""
    url = f"https://store.steampowered.com/api/appdetails?appids={appid}&filters=basic"
    async with aiohttp.ClientSession() as session:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            if resp.status != 200:
                return None
            data = await resp.json(content_type=None)

    app_data = data.get(str(appid), {})
    if not app_data.get("success"):
        return None
    return app_data["data"].get("name")


async def fetch_feed_entries(appid: str) -> list[dict]:
    """
    Fetch and parse the Steam RSS feed for a given AppID.
    Returns a list of entry dicts: {id, title, url, summary, published}.
    """
    url = STEAM_RSS_URL.format(appid=appid)
    async with aiohttp.ClientSession() as session:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            if resp.status != 200:
                logger.warning(
                    "Non-200 from Steam RSS for appid %s: %s", appid, resp.status
                )
                return []
            text = await resp.text()

    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as exc:
        logger.error("Failed to parse RSS for appid %s: %s", appid, exc)
        return []

    # Steam RSS is standard RSS 2.0
    entries = []
    for item in root.findall(".//item"):
        entry_id = (item.findtext("guid") or item.findtext("link") or "").strip()
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        summary = (item.findtext("description") or "").strip()
        published = (item.findtext("pubDate") or "").strip()

        if not entry_id:
            continue

        entries.append(
            {
                "id": entry_id,
                "title": title,
                "url": link,
                "summary": summary[:300] + "..." if len(summary) > 300 else summary,
                "published": published,
            }
        )

    return entries


# ---------------------------------------------------------------------------
# Embed builder
# ---------------------------------------------------------------------------


def build_embed(game_name: str, appid: str, entry: dict) -> discord.Embed:
    embed = discord.Embed(
        title=f"🎮 {game_name} — {entry['title']}",
        url=entry["url"] or STEAM_APP_URL.format(appid=appid),
        description=entry["summary"] or None,
        color=0x1B2838,  # Steam dark blue
        timestamp=datetime.utcnow(),
    )
    embed.set_footer(text=f"Steam AppID: {appid}")
    return embed


# ---------------------------------------------------------------------------
# Cog
# ---------------------------------------------------------------------------


class SteamCog(commands.Cog, name="Steam"):
    """Steam patch notes tracker."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.poll_feeds.start()

    def cog_unload(self) -> None:
        self.poll_feeds.cancel()

    # -----------------------------------------------------------------------
    # Background task
    # -----------------------------------------------------------------------

    @tasks.loop(minutes=POLL_INTERVAL_MINUTES)
    async def poll_feeds(self) -> None:
        feeds = await db.get_all_feeds()
        if not feeds:
            return

        default_channel_id = await db.get_config("default_channel_id")

        for feed in feeds:
            appid = feed["appid"]
            channel_id = feed["channel_id"] or default_channel_id

            if not channel_id:
                logger.warning(
                    "No channel configured for appid %s and no default set", appid
                )
                continue

            channel = self.bot.get_channel(int(channel_id))
            if not channel:
                logger.warning("Could not find channel %s", channel_id)
                continue

            try:
                entries = await fetch_feed_entries(appid)
            except Exception as exc:  # noqa: BLE001
                logger.error("Error fetching feed for appid %s: %s", appid, exc)
                continue

            if not entries:
                continue

            last_entry_id = feed["last_entry_id"]

            # Find new entries — everything before we hit last_entry_id
            new_entries = []
            for entry in entries:
                if entry["id"] == last_entry_id:
                    break
                new_entries.append(entry)

            if not new_entries:
                continue

            # Post oldest first
            for entry in reversed(new_entries):
                embed = build_embed(feed["game_name"], appid, entry)
                await channel.send(embed=embed)
                await asyncio.sleep(1)  # Avoid rate limits on multi-entry bursts

            await db.update_last_entry(appid, entries[0]["id"])
            logger.info(
                "Posted %d new entries for %s (%s)",
                len(new_entries),
                feed["game_name"],
                appid,
            )

    @poll_feeds.before_loop
    async def before_poll(self) -> None:
        await self.bot.wait_until_ready()

    # -----------------------------------------------------------------------
    # Shared resolution helper with confirmation UI
    # -----------------------------------------------------------------------

    async def _resolve_and_confirm(
        self,
        ctx_or_interaction,
        query: str,
    ) -> dict | None:
        """
        Resolve query to a single game dict, prompting for confirmation
        when multiple results are found. Returns None if cancelled or not found.
        Works with both prefix Context and slash Interaction.
        """
        is_slash = isinstance(ctx_or_interaction, discord.Interaction)

        async def send(content=None, embed=None, view=None):
            if is_slash:
                if ctx_or_interaction.response.is_done():
                    return await ctx_or_interaction.followup.send(
                        content=content, embed=embed, view=view
                    )
                return await ctx_or_interaction.response.send_message(
                    content=content, embed=embed, view=view
                )
            return await ctx_or_interaction.send(
                content=content, embed=embed, view=view
            )

        candidates = await resolve_appid(query)

        if not candidates:
            await send(content="No games found for that query.")
            return None

        if len(candidates) == 1:
            return candidates[0]

        # Multiple results — present a choice view
        view = GamePickerView(candidates)
        lines = "\n".join(
            f"`{i + 1}.` **{c['name']}** (AppID: `{c['appid']}`)"
            for i, c in enumerate(candidates)
        )
        await send(content=f"Found multiple results, pick one:\n{lines}", view=view)
        await view.wait()
        return view.selected

    # -----------------------------------------------------------------------
    # /steam add
    # -----------------------------------------------------------------------

    @discord.slash_command(name="steam", description="Steam patch notes commands")
    async def steam_slash(self, ctx: discord.ApplicationContext) -> None:
        pass

    steam_group = discord.SlashCommandGroup("steam", "Steam patch notes commands")

    @steam_group.command(name="add", description="Track patch notes for a game")
    async def steam_add_slash(
        self,
        ctx: discord.ApplicationContext,
        query: str,
        channel: discord.TextChannel | None = None,
    ) -> None:
        await ctx.defer()
        await self._add(ctx.interaction, query, channel)

    @commands.command(
        name="steam_add", help="Track patch notes. Usage: !steam_add <game> [#channel]"
    )
    async def steam_add_prefix(
        self,
        ctx: commands.Context,
        *,
        query: str,
    ) -> None:
        # Parse optional trailing channel mention
        channel = None
        if ctx.message.channel_mentions:
            channel = ctx.message.channel_mentions[0]
            query = query.replace(channel.mention, "").strip()
        await self._add(ctx, query, channel)

    async def _add(
        self, ctx_or_interaction, query: str, channel: discord.TextChannel | None
    ) -> None:
        game = await self._resolve_and_confirm(ctx_or_interaction, query)
        if not game:
            return

        appid = game["appid"]
        game_name = game["name"]

        existing = await db.get_feed(appid)
        if existing:
            await self._send(
                ctx_or_interaction, f" **{game_name}** is already being tracked."
            )
            return

        # Resolve channel
        channel_id = None
        if channel:
            channel_id = str(channel.id)
        else:
            default = await db.get_config("default_channel_id")
            if not default:
                await self._send(
                    ctx_or_interaction,
                    "No default channel set. Use `/config setchannel` or pass a channel.",
                )
                return

        await db.add_feed(appid, game_name, channel_id)

        # Seed last_entry_id with the most recent entry so we don't
        # spam historical patch notes on first poll
        entries = await fetch_feed_entries(appid)
        if entries:
            await db.update_last_entry(appid, entries[0]["id"])

        await self._send(
            ctx_or_interaction,
            f"Now tracking **{game_name}** (AppID: `{appid}`).",
        )

    # -----------------------------------------------------------------------
    # /steam remove
    # -----------------------------------------------------------------------

    @steam_group.command(name="remove", description="Stop tracking a game")
    async def steam_remove_slash(
        self,
        ctx: discord.ApplicationContext,
        query: str,
    ) -> None:
        await ctx.defer()
        await self._remove(ctx.interaction, query)

    @commands.command(
        name="steam_remove",
        help="Stop tracking a game. Usage: !steam_remove <appid|name>",
    )
    async def steam_remove_prefix(self, ctx: commands.Context, *, query: str) -> None:
        await self._remove(ctx, query)

    async def _remove(self, ctx_or_interaction, query: str) -> None:
        # Allow removal by AppID directly without a Steam API lookup
        if query.isdigit():
            feed = await db.get_feed(query)
            if not feed:
                await self._send(
                    ctx_or_interaction, f"AppID `{query}` is not being tracked."
                )
                return
            await db.remove_feed(query)
            await self._send(
                ctx_or_interaction, f"Stopped tracking **{feed['game_name']}**."
            )
            return

        game = await self._resolve_and_confirm(ctx_or_interaction, query)
        if not game:
            return

        removed = await db.remove_feed(game["appid"])
        if removed:
            await self._send(
                ctx_or_interaction, f"Stopped tracking **{game['name']}**."
            )
        else:
            await self._send(
                ctx_or_interaction, f" **{game['name']}** is not being tracked."
            )

    # -----------------------------------------------------------------------
    # /steam list
    # -----------------------------------------------------------------------

    @steam_group.command(name="list", description="List tracked games")
    async def steam_list_slash(self, ctx: discord.ApplicationContext) -> None:
        await ctx.defer()
        await self._list(ctx.interaction)

    @commands.command(name="steam_list", help="List all tracked games")
    async def steam_list_prefix(self, ctx: commands.Context) -> None:
        await self._list(ctx)

    async def _list(self, ctx_or_interaction) -> None:
        feeds = await db.get_all_feeds()
        default_channel_id = await db.get_config("default_channel_id")

        if not feeds:
            await self._send(ctx_or_interaction, "No games are being tracked yet.")
            return

        lines = []
        for feed in feeds:
            channel_id = feed["channel_id"] or default_channel_id
            channel_str = f"<#{channel_id}>" if channel_id else "no channel"
            lines.append(
                f"• **{feed['game_name']}** — AppID `{feed['appid']}` → {channel_str}"
            )

        embed = discord.Embed(
            title=" Tracked Games",
            description="\n".join(lines),
            color=0x1B2838,
        )
        await self._send(ctx_or_interaction, embed=embed)

    # -----------------------------------------------------------------------
    # Utility
    # -----------------------------------------------------------------------

    @staticmethod
    async def _send(
        ctx_or_interaction,
        content: str | None = None,
        embed: discord.Embed | None = None,
    ) -> None:
        if isinstance(ctx_or_interaction, discord.Interaction):
            if ctx_or_interaction.response.is_done():
                await ctx_or_interaction.followup.send(content=content, embed=embed)
            else:
                await ctx_or_interaction.response.send_message(
                    content=content, embed=embed
                )
        else:
            await ctx_or_interaction.send(content=content, embed=embed)


# ---------------------------------------------------------------------------
# Game picker view for multi-result searches
# ---------------------------------------------------------------------------


class GamePickerView(discord.ui.View):
    def __init__(self, candidates: list[dict]) -> None:
        super().__init__(timeout=30)
        self.selected: dict | None = None

        for i, candidate in enumerate(candidates):
            self.add_item(
                GamePickerButton(
                    label=f"{i + 1}. {candidate['name'][:50]}", candidate=candidate
                )
            )

        cancel_btn = discord.ui.Button(label="Cancel", style=discord.ButtonStyle.danger)

        async def cancel_callback(interaction: discord.Interaction) -> None:
            self.selected = None
            self.stop()
            await interaction.response.defer()

        cancel_btn.callback = cancel_callback
        self.add_item(cancel_btn)


class GamePickerButton(discord.ui.Button):
    def __init__(self, label: str, candidate: dict) -> None:
        super().__init__(label=label, style=discord.ButtonStyle.primary)
        self.candidate = candidate

    async def callback(self, interaction: discord.Interaction) -> None:
        view: GamePickerView = self.view
        view.selected = self.candidate
        view.stop()
        await interaction.response.defer()


# ---------------------------------------------------------------------------
# Config cog (setchannel lives here for now)
# ---------------------------------------------------------------------------


class ConfigCog(commands.Cog, name="Config"):
    """Bot configuration commands."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    config_group = discord.SlashCommandGroup("config", "Bot configuration")

    @config_group.command(
        name="setchannel", description="Set the default channel for feed posts"
    )
    async def setchannel_slash(
        self,
        ctx: discord.ApplicationContext,
        channel: discord.TextChannel,
    ) -> None:
        await db.set_config("default_channel_id", str(channel.id))
        await ctx.respond(f"Default channel set to {channel.mention}.")

    @commands.command(
        name="setchannel", help="Set default feed channel. Usage: !setchannel #channel"
    )
    async def setchannel_prefix(
        self, ctx: commands.Context, channel: discord.TextChannel
    ) -> None:
        await db.set_config("default_channel_id", str(channel.id))
        await ctx.send(f"Default channel set to {channel.mention}.")


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(SteamCog(bot))
    await bot.add_cog(ConfigCog(bot))
