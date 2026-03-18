import os
from typing import Any
from urllib.parse import quote

import aiohttp
import discord
from discord import app_commands
from dotenv import load_dotenv


load_dotenv()

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_ID_RAW = os.getenv("GUILD_ID")
GUILD_ID = int(GUILD_ID_RAW) if GUILD_ID_RAW and GUILD_ID_RAW.isdigit() else None


class TurkuvazBot(discord.Client):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self) -> None:
        if GUILD_ID is not None:
            guild = discord.Object(id=GUILD_ID)
            self.tree.clear_commands(guild=guild)
            await self.tree.sync(guild=guild)

        await self.tree.sync()


bot = TurkuvazBot()


@bot.tree.command(name="merhaba", description="Bot selam verir")
async def merhaba(interaction: discord.Interaction) -> None:
    await interaction.response.send_message(f"Sa {interaction.user.mention}!d İnş günün iyidr yahu 👋")


@bot.tree.command(name="yardim", description="Komut listesini gösterir")
async def yardim(interaction: discord.Interaction) -> None:
    message = (
        "📘 **Komutlar**\n"
        "- `/merhaba` → Bot selam verir.\n"
        "- `/havadurumu <target>` → Girilen yerin hava durumunu getirir.\n"
        "- `/dolarkuru` → 1 USD'nin güncel TRY değerini gösterir.\n"
        "- `/pantolonumuindir` → Boş komut iskeleti."
    )
    await interaction.response.send_message(message)


@bot.tree.command(name="pantolonumuindir", description="Boş komut")
async def pantolonumuindir(interaction: discord.Interaction) -> None:
    embed = discord.Embed(description="Komut aktif edildi")
    embed.set_image(url="https://i.hizliresim.com/ff01j53.png")
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="havadurumu", description="Girilen yerin hava durumunu getirir")
@app_commands.describe(target="Şehir ya da lokasyon adı")
async def havadurumu(interaction: discord.Interaction, target: str) -> None:
    await interaction.response.defer(thinking=True)

    geocode_url = (
        "https://geocoding-api.open-meteo.com/v1/search"
        f"?name={quote(target)}&count=1&language=tr&format=json"
    )

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(geocode_url, timeout=15) as response:
                if response.status != 200:
                    await interaction.followup.send("Konum bilgisi alınamadı. Lütfen tekrar dene.")
                    return

                geocode_data: dict[str, Any] = await response.json()

            results = geocode_data.get("results")
            if not results:
                await interaction.followup.send(f"`{target}` için konum bulunamadı.")
                return

            location = results[0]
            latitude = location.get("latitude")
            longitude = location.get("longitude")

            if latitude is None or longitude is None:
                await interaction.followup.send("Konum koordinatları alınamadı.")
                return

            weather_url = (
                "https://api.open-meteo.com/v1/forecast"
                f"?latitude={latitude}&longitude={longitude}"
                "&current=temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code"
                "&timezone=auto"
            )

            async with session.get(weather_url, timeout=15) as response:
                if response.status != 200:
                    await interaction.followup.send("Hava durumu alınamadı. Lütfen tekrar dene.")
                    return

                data: dict[str, Any] = await response.json()

        current = data.get("current", {})
        if not current:
            await interaction.followup.send("Anlık hava durumu verisi bulunamadı.")
            return

        temp_c = current.get("temperature_2m", "?")
        feels_like = current.get("apparent_temperature", "?")
        humidity = current.get("relative_humidity_2m", "?")
        wind_kmph = current.get("wind_speed_10m", "?")
        weather_code = current.get("weather_code")

        weather_code_map = {
            0: "Açık",
            1: "Az bulutlu",
            2: "Parçalı bulutlu",
            3: "Kapalı",
            45: "Sisli",
            48: "Kırağı sisli",
            51: "Hafif çisenti",
            53: "Orta çisenti",
            55: "Yoğun çisenti",
            61: "Hafif yağmur",
            63: "Orta yağmur",
            65: "Şiddetli yağmur",
            71: "Hafif kar",
            73: "Orta kar",
            75: "Yoğun kar",
            80: "Hafif sağanak",
            81: "Orta sağanak",
            82: "Şiddetli sağanak",
            95: "Gök gürültülü fırtına",
            96: "Dolu ihtimalli fırtına",
            99: "Yoğun dolu ihtimalli fırtına",
        }
        description = weather_code_map.get(weather_code, "Bilinmiyor")

        location_name = location.get("name", target)
        country = location.get("country", "")
        admin1 = location.get("admin1", "")
        location_label_parts = [part for part in [location_name, admin1, country] if part]
        location_label = ", ".join(location_label_parts)

        message = (
            f"📍 **{location_label or target}** için anlık hava durumu\n"
            f"- Durum: **{description}**\n"
            f"- Sıcaklık: **{temp_c}°C**\n"
            f"- Hissedilen: **{feels_like}°C**\n"
            f"- Nem: **%{humidity}**\n"
            f"- Rüzgar: **{wind_kmph} km/s**"
        )
        await interaction.followup.send(message)
    except Exception:
        await interaction.followup.send("Hava durumu sorgusunda bir hata oluştu.")


@bot.tree.command(name="dolarkuru", description="1 USD'nin güncel TRY değerini getirir")
async def dolarkuru(interaction: discord.Interaction) -> None:
    await interaction.response.defer(thinking=True)

    rate_url = "https://open.er-api.com/v6/latest/USD"

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(rate_url, timeout=15) as response:
                if response.status != 200:
                    await interaction.followup.send("Dolar kuru alınamadı. Lütfen daha sonra tekrar dene.")
                    return

                data: dict[str, Any] = await response.json()

        rates = data.get("rates", {})
        try_rate = rates.get("TRY")

        if not try_rate:
            await interaction.followup.send("TRY kuru verisi bulunamadı.")
            return

        await interaction.followup.send(f"💵 1 USD = **{try_rate:.4f} TRY**, bu devirde PC toplanmaz.")
    except Exception:
        await interaction.followup.send("Dolar kuru sorgusunda bir hata oluştu.")


def main() -> None:
    if not DISCORD_TOKEN:
        raise ValueError("DISCORD_TOKEN bulunamadı. .env dosyasına ekleyin.")

    bot.run(DISCORD_TOKEN)


if __name__ == "__main__":
    main()
