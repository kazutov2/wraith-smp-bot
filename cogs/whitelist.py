import discord
from discord import app_commands
from discord.ext import commands
import json

def load_config():
    with open("config.json", "r", encoding="utf-8") as f:
        return json.load(f)

def save_config(data):
    with open("config.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

class Whitelist(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # 8. เพิ่มแอดมินที่บอทจะไม่ยุ่ง
    @app_commands.command(name="addadmin", description="เพิ่มรายชื่อแอดมินที่ได้รับการยกเว้น (บอทจะไม่ลบข้อความหรือแบน)")
    @app_commands.describe(user="เลือกแอดมินที่ต้องการยกเว้น")
    @app_commands.checks.has_permissions(administrator=True)
    async def add_admin(self, interaction: discord.Interaction, user: discord.Member):
        data = load_config()
        if user.id not in data["whitelist_users"]:
            data["whitelist_users"].append(user.id)
            save_config(data)
            await interaction.response.send_message(f"🛡️ เพิ่ม {user.mention} เข้ารายชื่อยกเว้นแล้ว (บอทจะไม่ยุ่งกับคนนี้)")
        else:
            await interaction.response.send_message(f"⚠️ {user.mention} อยู่ในรายชื่อยกเว้นอยู่แล้ว", ephemeral=True)

    # 9. ลบรายชื่อแอดมินที่ยกเว้นไว้
    @app_commands.command(name="removeadmin", description="ลบรายชื่อแอดมินออกจากรายการยกเว้น")
    @app_commands.describe(user="เลือกแอดมินที่ต้องการลบออกจากรายการยกเว้น")
    @app_commands.checks.has_permissions(administrator=True)
    async def remove_admin(self, interaction: discord.Interaction, user: discord.Member):
        data = load_config()
        if user.id in data["whitelist_users"]:
            data["whitelist_users"].remove(user.id)
            save_config(data)
            await interaction.response.send_message(f"🗑️ ลบ {user.mention} ออกจากรายชื่อยกเว้นแล้ว (บอทจะตรวจสอบตามปกติ)")
        else:
            await interaction.response.send_message(f"⚠️ ไม่พบชื่อ {user.mention} ในรายชื่อยกเว้น", ephemeral=True)

async def setup(bot):
    await bot.add_cog(Whitelist(bot))