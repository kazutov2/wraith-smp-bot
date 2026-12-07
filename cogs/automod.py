import discord
from discord import app_commands
from discord.ext import commands
import json
import re
from datetime import timedelta
from collections import defaultdict

def load_config():
    with open("config.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    # อัปเดตโครงสร้างอัตโนมัติเผื่อไฟล์ config.json เก่ายังไม่มีคีย์นี้
    if "spam_log_channel" not in data:
        data["spam_log_channel"] = None
    return data

def save_config(data):
    with open("config.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

class AutoMod(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.spam_tracker = defaultdict(int)

    # ตัวช่วยแปลงเวลา เช่น 10s, 5m, 1h, 1d เป็นวินาที
    def parse_time(self, time_str: str) -> int:
        match = re.match(r"^(\d+)([smhd])$", time_str.lower().strip())
        if not match:
            return -1
        val, unit = int(match.group(1)), match.group(2)
        multipliers = {"s": 1, "m": 60, "h": 3600, "d": 86400}
        seconds = val * multipliers[unit]
        if 1 <= seconds <= 86400:
            return seconds
        return -1

    # 3. เพิ่มคำกันสแปม
    @app_commands.command(name="addspam", description="เพิ่มคำกันสแปม ตั้งจำนวนครั้งที่พิมพ์ได้ และเวลาลงโทษ (1s ถึง 1d)")
    @app_commands.describe(
        word="คำหรือตัวอักษรที่ห้ามสแปม (เช่น . หรือ 1)",
        max_count="จำนวนครั้งที่พิมพ์ซ้ำได้ก่อนโดนลงโทษ (เช่น 5)",
        duration="ระยะเวลาแบนชั่วคราว 1วิ-1วัน (ใส่ตัวเลขตามด้วย s=วิ, m=นาที, h=ชม., d=วัน เช่น 10m)"
    )
    @app_commands.checks.has_permissions(administrator=True)
    async def add_spam(self, interaction: discord.Interaction, word: str, max_count: int, duration: str):
        seconds = self.parse_time(duration)
        if seconds == -1:
            return await interaction.response.send_message("❌ รูปแบบเวลาไม่ถูกต้อง! ต้องอยู่ระหว่าง `1s` ถึง `1d` (เช่น `10s`, `10m`, `1h`, `1d`)", ephemeral=True)

        data = load_config()
        data["spam_words"][word.lower()] = {"count": max_count, "duration": seconds}
        save_config(data)
        await interaction.response.send_message(f"✅ ตั้งค่ากันสแปมคำว่า **`{word}`** เรียบร้อย (พิมพ์ครบ **{max_count}** ครั้ง -> แบนชั่วคราว **{duration}**)")

    # 3.1 ยกเลิกคำกันสแปม
    @app_commands.command(name="removespam", description="ยกเลิกคำกันสแปมที่ตั้งไว้")
    @app_commands.describe(word="คำที่ต้องการยกเลิก")
    @app_commands.checks.has_permissions(administrator=True)
    async def remove_spam(self, interaction: discord.Interaction, word: str):
        data = load_config()
        if word.lower() in data["spam_words"]:
            del data["spam_words"][word.lower()]
            save_config(data)
            await interaction.response.send_message(f"🗑️ ลบคำกันสแปม **`{word}`** ออกแล้ว")
        else:
            await interaction.response.send_message(f"⚠️ ไม่พบคำว่า `{word}` ในรายการคำกันสแปม", ephemeral=True)

    # 3.2 เลือกห้องส่งรายงานเมื่อมีคนโดนลงโทษจากระบบกันสแปม
    @app_commands.command(name="spamlog", description="เลือกห้องสำหรับส่งรายงานเมื่อมีคนพิมพ์คำกันสแปมครบกำหนดและโดนแบนเวลา")
    @app_commands.describe(log_channel="เลือกห้องข้อความที่จะให้บอทส่งรายงาน")
    @app_commands.checks.has_permissions(administrator=True)
    async def set_spam_log(self, interaction: discord.Interaction, log_channel: discord.TextChannel):
        data = load_config()
        data["spam_log_channel"] = log_channel.id
        save_config(data)
        await interaction.response.send_message(f"📋 ตั้งค่าห้องรายงานระบบกันสแปมไปที่ {log_channel.mention} เรียบร้อยแล้ว")

    # 5. บล็อกคำเชิญดิส
    @app_commands.command(name="invitelink", description="ตั้งค่าระบบบล็อกลิ้งค์เชิญ Discord")
    @app_commands.describe(
        status="เปิด หรือ ปิด ระบบ",
        log_channel="เลือกห้องสำหรับส่งรายงานเมื่อมีคนส่งลิ้งค์",
        punishment="เลือกบทลงโทษ (แบนชั่วคราว หรือ แบนถาวร)",
        duration="เวลาแบนชั่วคราว (เช่น 10m, 1h, 1d) *ใส่เฉพาะตอนเลือกแบนชั่วคราว"
    )
    @app_commands.choices(
        status=[
            app_commands.Choice(name="เปิดใช้งาน (ON)", value="on"),
            app_commands.Choice(name="ปิดใช้งาน (OFF)", value="off")
        ],
        punishment=[
            app_commands.Choice(name="แบนแบบเวลา (Timeout)", value="timeout"),
            app_commands.Choice(name="แบนถาวร (Ban)", value="ban")
        ]
    )
    @app_commands.checks.has_permissions(administrator=True)
    async def setup_invite_block(
        self, 
        interaction: discord.Interaction, 
        status: app_commands.Choice[str], 
        log_channel: discord.TextChannel,
        punishment: app_commands.Choice[str],
        duration: str = "10m"
    ):
        data = load_config()
        if status.value == "off":
            data["invite_block"]["enabled"] = False
            save_config(data)
            return await interaction.response.send_message("🔴 **ปิด** ระบบบล็อกลิ้งค์เชิญ Discord แล้ว")

        seconds = self.parse_time(duration) if punishment.value == "timeout" else 0
        if punishment.value == "timeout" and seconds == -1:
            return await interaction.response.send_message("❌ รูปแบบเวลาไม่ถูกต้อง (ตัวอย่าง: `10m`, `1h`, `1d`)", ephemeral=True)

        data["invite_block"] = {
            "enabled": True,
            "log_channel": log_channel.id,
            "action": punishment.value,
            "duration": seconds
        }
        save_config(data)
        
        punish_text = f"แบนแบบเวลา ({duration})" if punishment.value == "timeout" else "แบนถาวร"
        await interaction.response.send_message(
            f"🟢 **เปิด** ระบบบล็อกลิ้งค์เชิญ Discord แล้ว\n"
            f"• ห้องส่งรายงาน: {log_channel.mention}\n"
            f"• บทลงโทษ: **{punish_text}**"
        )

    # 6. เพิ่มคำต้องห้าม
    @app_commands.command(name="addbadword", description="เพิ่มคำต้องห้าม (พิมพ์ปุ๊บลบทันที) และแสดงรายการคำทั้งหมด")
    @app_commands.describe(word="คำต้องห้ามที่ต้องการเพิ่ม")
    @app_commands.checks.has_permissions(administrator=True)
    async def add_badword(self, interaction: discord.Interaction, word: str):
        data = load_config()
        w = word.lower().strip()
        if w not in data["bad_words"]:
            data["bad_words"].append(w)
            save_config(data)
        
        all_words = ", ".join([f"`{x}`" for x in data["bad_words"]]) or "ไม่มี"
        await interaction.response.send_message(
            f"✅ เพิ่มคำต้องห้าม **`{w}`** เรียบร้อย\n"
            f"📋 **รายชื่อคำต้องห้ามทั้งหมดตอนนี้:** {all_words}"
        )

    # 7. ลบคำต้องห้าม
    @app_commands.command(name="removebadword", description="ยกเลิกคำต้องห้ามที่มีอยู่")
    @app_commands.describe(word="คำต้องห้ามที่ต้องการลบออก")
    @app_commands.checks.has_permissions(administrator=True)
    async def remove_badword(self, interaction: discord.Interaction, word: str):
        data = load_config()
        w = word.lower().strip()
        if w in data["bad_words"]:
            data["bad_words"].remove(w)
            save_config(data)
            all_words = ", ".join([f"`{x}`" for x in data["bad_words"]]) or "ไม่มี"
            await interaction.response.send_message(
                f"🗑️ ลบคำต้องห้าม **`{w}`** ออกแล้ว\n"
                f"📋 **รายชื่อคำต้องห้ามที่เหลืออยู่:** {all_words}"
            )
        else:
            await interaction.response.send_message(f"⚠️ ไม่พบคำว่า `{w}` ในรายการคำต้องห้าม", ephemeral=True)

    # ระบบตรวจจับข้อความอัตโนมัติ
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return

        data = load_config()

        # 8. เช็คว่าเป็นแอดมินที่ถูกยกเว้นไว้หรือไม่
        if message.author.id in data["whitelist_users"]:
            return

        content_lower = message.content.lower()

        # เช็ค 5: บล็อกลิ้งค์เชิญ Discord
        if data["invite_block"]["enabled"]:
            invite_pattern = r"(discord\.gg/|discord\.com/invite/|discordapp\.com/invite/)"
            if re.search(invite_pattern, content_lower):
                await message.delete()
                action = data["invite_block"]["action"]
                log_ch_id = data["invite_block"]["log_channel"]
                
                if action == "timeout":
                    sec = data["invite_block"]["duration"]
                    await message.author.timeout(timedelta(seconds=sec), reason="ส่งลิ้งค์เชิญ Discord")
                    punish_desc = f"แบนแบบเวลา {sec} วินาที"
                else:
                    await message.author.ban(reason="ส่งลิ้งค์เชิญ Discord")
                    punish_desc = "แบนถาวร"

                if log_ch_id:
                    log_ch = message.guild.get_channel(log_ch_id)
                    if log_ch:
                        embed = discord.Embed(title="🚨 ตรวจพบการส่งลิ้งค์เชิญ Discord", color=discord.Color.orange())
                        embed.add_field(name="ผู้ส่ง", value=f"{message.author.mention} (`{message.author.id}`)", inline=True)
                        embed.add_field(name="ในห้อง", value=message.channel.mention, inline=True)
                        embed.add_field(name="บทลงโทษ", value=punish_desc, inline=False)
                        embed.add_field(name="ข้อความที่ส่ง", value=f"```{message.content}```", inline=False)
                        await log_ch.send(embed=embed)
                return

        # เช็ค 6: คำต้องห้าม
        for bad_word in data["bad_words"]:
            if bad_word in content_lower:
                await message.delete()
                await message.channel.send(f"⚠️ {message.author.mention} ห้ามพิมพ์คำต้องห้ามในเซิร์ฟเวอร์!", delete_after=5)
                return

        # เช็ค 3: กันสแปมคำที่กำหนด
        for spam_word, info in data["spam_words"].items():
            if content_lower.strip() == spam_word:
                key = (message.guild.id, message.author.id, spam_word)
                self.spam_tracker[key] += 1
                
                if self.spam_tracker[key] >= info["count"]:
                    self.spam_tracker[key] = 0
                    reason_text = f"สแปมคำว่า '{spam_word}' ครบ {info['count']} ครั้ง"
                    await message.author.timeout(timedelta(seconds=info["duration"]), reason=reason_text)
                    
                    # แจ้งเตือนในห้องที่เกิดเหตุ
                    await message.channel.send(
                        f"🔇 {message.author.mention} ถูกแบนแบบเวลา **{info['duration']} วินาที** เนื่องจาก{reason_text}"
                    )

                    # ส่งรายงานไปห้องที่เลือกไว้ผ่านคำสั่ง /spamlog
                    spam_log_id = data.get("spam_log_channel")
                    if spam_log_id:
                        log_ch = message.guild.get_channel(spam_log_id)
                        if log_ch:
                            embed = discord.Embed(title="🚨 รายงานการลงโทษระบบกันสแปม", color=discord.Color.red())
                            embed.add_field(name="ผู้ถูกแบนเวลา", value=f"{message.author.mention} (`{message.author.id}`)", inline=True)
                            embed.add_field(name="ห้องที่สแปม", value=message.channel.mention, inline=True)
                            embed.add_field(name="สาเหตุ", value=reason_text, inline=False)
                            embed.add_field(name="ระยะเวลาที่โดน", value=f"**{info['duration']} วินาที**", inline=False)
                            await log_ch.send(embed=embed)
                return
            else:
                key = (message.guild.id, message.author.id, spam_word)
                if key in self.spam_tracker:
                    self.spam_tracker[key] = 0

async def setup(bot):
    await bot.add_cog(AutoMod(bot))