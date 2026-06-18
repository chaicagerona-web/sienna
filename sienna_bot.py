# ============================================================
#  Roblox Discord Bot
#  Commands:
#    !gamepass <gamepass_id>   — info about a gamepass
#    !gamepasses <user_id>     — list a user's gamepasses
#    !tax <robux>              — calc after 30% tax
#    !profit <robux>           — listing price for target profit
#    !help                     — show all commands
# ============================================================

import math
import discord
import aiohttp
from discord.ext import commands

# ── Paste your NEW token here ──────────────────────────────
BOT_TOKEN = "MTUxNzIzNDI5Nzg4OTYyMDAwMA.GtAXVU.Ydrsf3i5eoXqr8JOQEGHpSKrZXifUlAGQoZ1AI"
# ──────────────────────────────────────────────────────────

ROBLOX_TAX = 0.30

# Bot setup
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)


# ── Roblox helpers ─────────────────────────────────────────

async def get_gamepass(gamepass_id: int):
    url = f"https://economy.roblox.com/v1/game-passes/{gamepass_id}/game-pass-product-info"
    async with aiohttp.ClientSession() as s:
        async with s.get(url) as r:
            if r.status == 200:
                return await r.json()
    return None

async def get_username(user_id: int):
    url = f"https://users.roblox.com/v1/users/{user_id}"
    async with aiohttp.ClientSession() as s:
        async with s.get(url) as r:
            if r.status == 200:
                data = await r.json()
                return data.get("name", "Unknown")
    return None

async def get_user_gamepasses(user_id: int):
    url = (
        f"https://www.roblox.com/users/inventory/list-json"
        f"?userId={user_id}&assetTypeId=34&itemsPerPage=100"
    )
    async with aiohttp.ClientSession() as s:
        async with s.get(url) as r:
            if r.status == 200:
                data = await r.json()
                return data.get("Data", {}).get("Items", [])
    return []


# ── Tax helpers ────────────────────────────────────────────

def after_tax(price: int):
    tax = math.floor(price * ROBLOX_TAX)
    return {"price": price, "tax": tax, "received": price - tax}

def needed_price(target: int):
    price = math.ceil(target / (1 - ROBLOX_TAX))
    tax = price - target
    return {"target": target, "price": price, "tax": tax}


# ── Events ─────────────────────────────────────────────────

@bot.event
async def on_ready():
    print(f"Bot is online as {bot.user}")
    await bot.change_presence(
        activity=discord.Game(name="!help | Roblox Tools")
    )

@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"❌ You forgot an argument! Type `!help` to see how to use the command.")
    elif isinstance(error, commands.BadArgument):
        await ctx.send("❌ That doesn't look like a valid number. Example: `!tax 500`")
    else:
        await ctx.send(f"❌ Something went wrong: {error}")


# ── Commands ───────────────────────────────────────────────

@bot.command(name="help")
async def help_cmd(ctx):
    e = discord.Embed(
        title="🎮 Roblox Bot — Help",
        color=discord.Color.green()
    )
    e.add_field(
        name="!gamepass <id>",
        value="Get info + tax breakdown for a Roblox gamepass.\nExample: `!gamepass 12345`",
        inline=False
    )
    e.add_field(
        name="!gamepasses <user_id>",
        value="List gamepasses created by a Roblox user.\nExample: `!gamepasses 1234567`",
        inline=False
    )
    e.add_field(
        name="!tax <robux>",
        value="See how much you get after the 30% Roblox tax.\nExample: `!tax 1000`",
        inline=False
    )
    e.add_field(
        name="!profit <robux>",
        value="Find the price to list at to earn a target amount.\nExample: `!profit 700`",
        inline=False
    )
    e.set_footer(text="Roblox takes 30% of every sale.")
    await ctx.send(embed=e)


@bot.command(name="gamepass")
async def gamepass_cmd(ctx, gamepass_id: int):
    await ctx.typing()
    data = await get_gamepass(gamepass_id)

    if data is None:
        await ctx.send(f"❌ Couldn't find a gamepass with ID `{gamepass_id}`. Double-check the ID.")
        return

    name        = data.get("Name", "Unknown")
    desc        = data.get("Description") or "No description."
    price       = data.get("PriceInRobux")
    for_sale    = data.get("IsForSale", False)
    creator     = data.get("Creator", {})
    c_name      = creator.get("Name", "Unknown")
    c_id        = creator.get("CreatorTargetId", 0)

    e = discord.Embed(
        title=f"🎟️ {name}",
        description=desc[:500],
        color=discord.Color.green(),
        url=f"https://www.roblox.com/game-pass/{gamepass_id}"
    )
    e.add_field(name="ID", value=f"`{gamepass_id}`", inline=True)
    e.add_field(
        name="Creator",
        value=f"[{c_name}](https://www.roblox.com/users/{c_id}/profile)",
        inline=True
    )
    e.add_field(name="For Sale", value="✅ Yes" if for_sale else "❌ No", inline=True)

    if price is not None:
        t = after_tax(price)
        e.add_field(name="Price",          value=f"{price:,} R$",          inline=True)
        e.add_field(name="Tax (30%)",      value=f"{t['tax']:,} R$",        inline=True)
        e.add_field(name="Seller Receives",value=f"{t['received']:,} R$",   inline=True)
    else:
        e.add_field(name="Price", value="Free", inline=True)

    e.set_footer(text="Data from Roblox Economy API")
    await ctx.send(embed=e)


@bot.command(name="gamepasses")
async def gamepasses_cmd(ctx, user_id: int):
    await ctx.typing()
    username = await get_username(user_id)
    if username is None:
        await ctx.send(f"❌ Couldn't find a Roblox user with ID `{user_id}`.")
        return

    items = await get_user_gamepasses(user_id)
    if not items:
        await ctx.send(f"No gamepasses found for **{username}** — their inventory may be private.")
        return

    lines = []
    for item in items[:25]:
        asset   = item.get("Item", {})
        a_id    = asset.get("AssetId", "?")
        a_name  = asset.get("Name", "Unknown")
        lines.append(f"• [{a_name}](https://www.roblox.com/game-pass/{a_id}) `{a_id}`")

    e = discord.Embed(
        title=f"🎟️ Gamepasses by {username}",
        description="\n".join(lines),
        color=discord.Color.green(),
        url=f"https://www.roblox.com/users/{user_id}/profile"
    )
    e.set_footer(text=f"Showing up to 25 results · User ID: {user_id}")
    await ctx.send(embed=e)


@bot.command(name="tax")
async def tax_cmd(ctx, robux: int):
    if robux <= 0:
        await ctx.send("❌ Please enter a number greater than 0.")
        return

    t = after_tax(robux)
    e = discord.Embed(title="💸 Tax Calculator", color=discord.Color.green())
    e.add_field(name="You List At",    value=f"{t['price']:,} R$",    inline=True)
    e.add_field(name="Roblox Takes",   value=f"{t['tax']:,} R$ (30%)", inline=True)
    e.add_field(name="You Receive",    value=f"{t['received']:,} R$", inline=True)
    e.set_footer(text="Roblox deducts 30% from every sale.")
    await ctx.send(embed=e)


@bot.command(name="profit")
async def profit_cmd(ctx, target: int):
    if target <= 0:
        await ctx.send("❌ Please enter a number greater than 0.")
        return

    p = needed_price(target)
    e = discord.Embed(title="🎯 Profit Calculator", color=discord.Color.green())
    e.add_field(name="You Want",       value=f"{p['target']:,} R$", inline=True)
    e.add_field(name="List Price",     value=f"{p['price']:,} R$",  inline=True)
    e.add_field(name="Tax Taken",      value=f"{p['tax']:,} R$",    inline=True)
    e.set_footer(text="List at the price above to receive your target after the 30% tax.")
    await ctx.send(embed=e)


# ── Run ────────────────────────────────────────────────────
bot.run(BOT_TOKEN)
