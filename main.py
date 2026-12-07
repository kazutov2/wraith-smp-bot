import discord
from discord.ext import commands
import os
import json
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

# สร้างไฟล์ config.json อัตโนมัติหากยังไม่มี
if not os.path.exists("config.json"):
    default_data = {
        "whitelist_users": [],
        "bad_words": [],
        "spam_words": {},       # รูปแบบ {"คำ": {"count": 5, "duration": 600}}
        "invite_block": {
            "enabled": False,
            "log_channel": None,
            "action": "timeout", # timeout หรือ ban
            "duration": 600      # วินาที (สำหรับ timeout)
        }
    }
    with open("config.json", "w", encoding="utf-8") as f:
        json.dump(default_data, f, ensure_ascii=False, indent=4)

class MyBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.all()
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        # โหลดไฟล์คำสั่งทั้งหมดในโฟลเดอร์ cogs
        for filename in os.listdir("./cogs"):
            if filename.endswith(".py"):
                await self.load_extension(f"cogs.{filename[:-3]}")
        
        # ซิงค์ Slash Commands (/)
        await self.tree.sync()
        print("✅ ซิงค์คำสั่ง Slash Commands เรียบร้อยแล้ว")

    async def on_ready(self):
        print(f"🤖 บอทออนไลน์แล้วในชื่อ: {self.user}")

bot = MyBot()
bot.run(TOKEN)