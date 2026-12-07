import discord
from discord import app_commands
from discord.ext import commands
import os

class Moderation(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # 1. คำสั่งแบน
    @app_commands.command(name="ban", description="แบนผู้ใช้ออกจากเซิร์ฟเวอร์ แจ้งเตือนในห้อง และส่ง DM แจ้งเหตุผล")
    @app_commands.describe(user="เลือกผู้ใช้ที่ต้องการแบน", reason="ระบุเหตุผลการแบน")
    @app_commands.checks.has_permissions(ban_members=True)
    async def ban_user(self, interaction: discord.Interaction, user: discord.Member, reason: str = "ไม่ระบุเหตุผล"):
        appeal_link = os.getenv("APPEAL_LINK", "ติดต่อแอดมินเซิร์ฟเวอร์")
        
        # พยายามส่ง DM หาผู้ใช้ก่อนแบน (ถ้าแบนก่อนจะส่ง DM ไม่ได้)
        try:
            dm_embed = discord.Embed(title="🔨 คุณถูกแบนออกจากเซิร์ฟเวอร์", color=discord.Color.red())
            dm_embed.add_field(name="เซิร์ฟเวอร์", value=interaction.guild.name, inline=False)
            dm_embed.add_field(name="เหตุผล", value=reason, inline=False)
            dm_embed.add_field(name="ติดต่อแอดมินเพื่อขอปลดแบน", value=appeal_link, inline=False)
            await user.send(embed=dm_embed)
            dm_status = "ส่ง DM แจ้งเตือนสำเร็จ"
        except discord.Forbidden:
            dm_status = "ไม่สามารถส่ง DM ได้ (ผู้ใช้ปิดรับข้อความ)"

        # สั่งแบน
        await user.ban(reason=reason)

        # ส่งข้อความประกาศค้างไว้ในห้องให้คนอื่นเห็น
        embed = discord.Embed(title="🚫 ประกาศการแบนผู้ใช้", color=discord.Color.dark_red())
        embed.add_field(name="ผู้ถูกแบน", value=f"{user.mention} (`{user.id}`)", inline=True)
        embed.add_field(name="แบนโดย", value=interaction.user.mention, inline=True)
        embed.add_field(name="เหตุผล", value=reason, inline=False)
        embed.set_footer(text=dm_status)

        await interaction.response.send_message(embed=embed)

    # 2. คำสั่งปลดแบนถาวร
    @app_commands.command(name="unban", description="ปลดแบนผู้ใช้ที่ถูกแบนถาวร (ใส่เลข ID ผู้ใช้)")
    @app_commands.describe(user_id="เลข User ID ของคนที่ต้องการปลดแบน")
    @app_commands.checks.has_permissions(ban_members=True)
    async def unban_user(self, interaction: discord.Interaction, user_id: str):
        try:
            user = await self.bot.fetch_user(int(user_id))
            await interaction.guild.unban(user)
            await interaction.response.send_message(f"✅ ปลดแบน **{user.name}** (`{user.id}`) เรียบร้อยแล้ว")
        except Exception as e:
            await interaction.response.send_message(f"❌ ไม่พบรายชื่อผู้ถูกแบน หรือใส่ ID ผิด: `{e}`", ephemeral=True)

    # 4. คำสั่งปลดแบนแบบเวลา (Timeout)
    @app_commands.command(name="untimeout", description="ปลดแบนแบบเวลา (ยกเลิกการติดคูลดาวน์พิมพ์แชท)")
    @app_commands.describe(user="เลือกผู้ใช้ที่ต้องการปลดเวลา")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def untimeout_user(self, interaction: discord.Interaction, user: discord.Member):
        if not user.is_timed_out():
            return await interaction.response.send_message("⚠️ ผู้ใช้นี้ไม่ได้ติดแบนแบบเวลาอยู่", ephemeral=True)
        
        await user.timeout(None, reason="ปลดแบนแบบเวลาโดยแอดมิน")
        await interaction.response.send_message(f"✅ ปลดแบนแบบเวลาให้ {user.mention} เรียบร้อยแล้ว สามารถพิมพ์ได้ตามปกติ")

async def setup(bot):
    await bot.add_cog(Moderation(bot))