import discord
from discord import app_commands
from discord.ext import commands
import json
import os
import re
from datetime import datetime

DATA_FILE = "reaction_roles.json"

def load_rr_data():
    if not os.path.exists(DATA_FILE):
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump({}, f, ensure_ascii=False, indent=4)
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_rr_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

def build_rr_embed(entry: dict, guild: discord.Guild) -> discord.Embed:
    title = entry.get("title", "รับยศ")
    description = entry.get("description", "")
    items = entry.get("items", [])

    lines = []
    if description:
        lines.append(description)
        lines.append("")

    for item in items:
        emoji_str = item["emoji"]
        role = guild.get_role(item["role_id"])
        role_mention = role.mention if role else f"<@&{item['role_id']}>"
        lines.append(f"┃ {emoji_str} = {role_mention}")

    embed = discord.Embed(
        title=f"🎉 | {title}",
        description="\n".join(lines) if lines else "ยังไม่มีรายการยศ",
        color=discord.Color.green(),
        timestamp=datetime.now()
    )
    embed.set_footer(text="Reaction Role • กดอิโมจิด้านล่างเพื่อรับ/ถอดยศ")
    if entry.get("image_url"):
        embed.set_image(url=entry["image_url"])
    return embed


class ConfirmAnnounceView(discord.ui.View):
    def __init__(self, author_id: int, target_channel: discord.TextChannel, role_mention: str, embed: discord.Embed):
        super().__init__(timeout=120)
        self.author_id = author_id
        self.target_channel = target_channel
        self.role_mention = role_mention
        self.embed = embed

    @discord.ui.button(label="ยืนยันประกาศ", style=discord.ButtonStyle.success, emoji="✅")
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            return await interaction.response.send_message("❌ เฉพาะผู้สั่งคำสั่งเท่านั้นที่กดยืนยันได้", ephemeral=True)

        content_text = self.role_mention if self.role_mention else None
        await self.target_channel.send(content=content_text, embed=self.embed)

        for child in self.children:
            child.disabled = True

        await interaction.response.edit_message(
            content=f"✅ ส่งประกาศไปยัง {self.target_channel.mention} เรียบร้อยแล้ว",
            embed=self.embed,
            view=self
        )
        self.stop()

    @discord.ui.button(label="ยกเลิก", style=discord.ButtonStyle.danger, emoji="✖️")
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.author_id:
            return await interaction.response.send_message("❌ เฉพาะผู้สั่งคำสั่งเท่านั้นที่กดยกเลิกได้", ephemeral=True)

        for child in self.children:
            child.disabled = True

        await interaction.response.edit_message(
            content="🗑️ ยกเลิกการส่งประกาศแล้ว",
            embed=None,
            view=self
        )
        self.stop()


class RolesAndAnnounce(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def _normalize_emoji(self, raw_emoji: str) -> str:
        raw_emoji = raw_emoji.strip()
        # รองรับ custom emoji รูปแบบ <:name:id> หรือ <a:name:id>
        custom_match = re.match(r"^<a?:([a-zA-Z0-9_]+):(\d+)>$", raw_emoji)
        if custom_match:
            return raw_emoji
        return raw_emoji

    # 1. สร้างกล่องกดอิโมจิรับยศ
    @app_commands.command(name="reactionrole_create", description="สร้างข้อความระบบกดอิโมจิรับยศ")
    @app_commands.describe(
        title="หัวข้อของกล่องรับยศ",
        channel="ห้องที่จะส่งข้อความรับยศ",
        description="รายละเอียดเพิ่มเติม (ใส่หรือไม่ใส่ก็ได้)",
        image_url="ลิ้งค์รูปภาพประกอบ (ใส่หรือไม่ใส่ก็ได้)"
    )
    @app_commands.checks.has_permissions(manage_roles=True)
    async def reactionrole_create(
        self,
        interaction: discord.Interaction,
        title: str,
        channel: discord.TextChannel,
        description: str = "",
        image_url: str = ""
    ):
        if image_url and not (image_url.startswith("http://") or image_url.startswith("https://")):
            return await interaction.response.send_message("❌ ลิ้งค์รูปภาพต้องขึ้นต้นด้วย `http://` หรือ `https://`", ephemeral=True)

        entry = {
            "guild_id": interaction.guild.id,
            "channel_id": channel.id,
            "title": title,
            "description": description,
            "image_url": image_url,
            "items": []
        }

        embed = build_rr_embed(entry, interaction.guild)
        sent_msg = await channel.send(embed=embed)

        data = load_rr_data()
        data[str(sent_msg.id)] = entry
        save_rr_data(data)

        await interaction.response.send_message(
            f"✅ สร้างกล่องรับยศใน {channel.mention} เรียบร้อยแล้ว\n"
            f"📌 Message ID สำหรับเพิ่ม/ลบยศ: `{sent_msg.id}`\n"
            f"ใช้คำสั่ง `/reactionrole_add` เพื่อเพิ่มยศและอิโมจิลงในกล่องนี้ต่อได้เลย",
            ephemeral=True
        )

    # 2. เพิ่มยศและอิโมจิเรียงลงมาในกล่องรับยศ
    @app_commands.command(name="reactionrole_add", description="เพิ่มยศและอิโมจิลงในกล่องกดอิโมจิรับยศ")
    @app_commands.describe(
        message_id="เลข Message ID ของข้อความกล่องรับยศ",
        role="เลือกยศที่ต้องการให้รับ",
        emoji="อิโมจิที่จะใช้กดรับยศ (เช่น ✅ หรือ <:ชื่อ:ไอดี>)"
    )
    @app_commands.checks.has_permissions(manage_roles=True)
    async def reactionrole_add(
        self,
        interaction: discord.Interaction,
        message_id: str,
        role: discord.Role,
        emoji: str
    ):
        data = load_rr_data()
        entry = data.get(message_id.strip())
        if not entry:
            return await interaction.response.send_message("❌ ไม่พบข้อมูลกล่องรับยศจาก Message ID นี้", ephemeral=True)

        clean_emoji = self._normalize_emoji(emoji)
        channel = interaction.guild.get_channel(entry["channel_id"])
        if not channel:
            return await interaction.response.send_message("❌ ไม่พบห้องที่เก็บข้อความรับยศนี้", ephemeral=True)

        try:
            target_msg = await channel.fetch_message(int(message_id.strip()))
        except Exception:
            return await interaction.response.send_message("❌ ไม่สามารถดึงข้อความต้นฉบับในห้องได้", ephemeral=True)

        try:
            await target_msg.add_reaction(clean_emoji)
        except Exception as e:
            return await interaction.response.send_message(f"❌ บอทไม่สามารถแปะอิโมจินี้ได้: `{e}`", ephemeral=True)

        # อัปเดตรายการใน entry
        updated = False
        for item in entry["items"]:
            if item["emoji"] == clean_emoji or item["role_id"] == role.id:
                item["emoji"] = clean_emoji
                item["role_id"] = role.id
                updated = True
                break

        if not updated:
            entry["items"].append({
                "emoji": clean_emoji,
                "role_id": role.id
            })

        new_embed = build_rr_embed(entry, interaction.guild)
        await target_msg.edit(embed=new_embed)
        save_rr_data(data)

        await interaction.response.send_message(
            f"✅ เพิ่ม {clean_emoji} = {role.mention} ลงในกล่องรับยศเรียบร้อยแล้ว",
            ephemeral=True
        )

    # 3a. ลบยศที่เลือกออกจากการ์ดรับยศ
    @app_commands.command(name="reactionrole_remove", description="ลบยศที่เลือกออกจากระบบกดอิโมจิรับยศ")
    @app_commands.describe(
        message_id="เลข Message ID ของข้อความกล่องรับยศ",
        role="เลือกยศที่ต้องการลบออกจากการ์ดรับยศ"
    )
    @app_commands.checks.has_permissions(manage_roles=True)
    async def reactionrole_remove(
        self,
        interaction: discord.Interaction,
        message_id: str,
        role: discord.Role
    ):
        data = load_rr_data()
        key = message_id.strip()
        entry = data.get(key)
        if not entry:
            return await interaction.response.send_message("❌ ไม่พบข้อมูลกล่องรับยศจาก Message ID นี้", ephemeral=True)

        removed_items = [item for item in entry["items"] if item["role_id"] == role.id]
        if not removed_items:
            return await interaction.response.send_message(f"⚠️ ไม่พบยศ {role.mention} ในกล่องรับยศนี้", ephemeral=True)

        entry["items"] = [item for item in entry["items"] if item["role_id"] != role.id]

        channel = interaction.guild.get_channel(entry["channel_id"])
        if channel:
            try:
                target_msg = await channel.fetch_message(int(key))
                for item in removed_items:
                    try:
                        await target_msg.clear_reaction(item["emoji"])
                    except Exception:
                        pass
                await target_msg.edit(embed=build_rr_embed(entry, interaction.guild))
            except Exception:
                pass

        save_rr_data(data)
        await interaction.response.send_message(
            f"🗑️ ลบยศ {role.mention} ออกจากกล่องรับยศเรียบร้อยแล้ว",
            ephemeral=True
        )

    # 3b. ลบยศทั้งหมดออกจากการ์ดรับยศ
    @app_commands.command(name="reactionrole_clear", description="ลบรายการยศทั้งหมดออกจากการ์ดรับยศ")
    @app_commands.describe(
        message_id="เลข Message ID ของข้อความกล่องรับยศ"
    )
    @app_commands.checks.has_permissions(manage_roles=True)
    async def reactionrole_clear(self, interaction: discord.Interaction, message_id: str):
        data = load_rr_data()
        key = message_id.strip()
        entry = data.get(key)
        if not entry:
            return await interaction.response.send_message("❌ ไม่พบข้อมูลกล่องรับยศจาก Message ID นี้", ephemeral=True)

        entry["items"] = []

        channel = interaction.guild.get_channel(entry["channel_id"])
        if channel:
            try:
                target_msg = await channel.fetch_message(int(key))
                await target_msg.clear_reactions()
                await target_msg.edit(embed=build_rr_embed(entry, interaction.guild))
            except Exception:
                pass

        save_rr_data(data)
        await interaction.response.send_message(
            "🗑️ ลบรายการยศทั้งหมดในกล่องรับยศนี้เรียบร้อยแล้ว",
            ephemeral=True
        )

    # 4. คำสั่งประกาศแบบมีตัวอย่างและปุ่มยืนยัน
    @app_commands.command(name="announce", description="สร้างประกาศพร้อมดูตัวอย่างและกดยืนยันก่อนส่ง")
    @app_commands.describe(
        title="หัวข้อประกาศ",
        message="รายละเอียดประกาศ (รองรับ # ตัวใหญ่ หรือ \\n ขึ้นบรรทัดใหม่)",
        channel="เลือกห้องที่จะส่งประกาศ",
        role="เลือกยศที่จะแท็กแจ้งเตือน (ใส่หรือไม่ใส่ก็ได้)"
    )
    @app_commands.checks.has_permissions(manage_messages=True)
    async def announce(
        self,
        interaction: discord.Interaction,
        title: str,
        message: str,
        channel: discord.TextChannel,
        role: discord.Role = None
    ):
        formatted_message = message.replace("\\n", "\n")
        role_mention = role.mention if role else ""

        preview_embed = discord.Embed(
            title=f"📢 {title}",
            description=formatted_message,
            color=discord.Color.blurple(),
            timestamp=datetime.now()
        )
        preview_embed.set_footer(text=f"ประกาศโดย {interaction.user.display_name}")

        view = ConfirmAnnounceView(
            author_id=interaction.user.id,
            target_channel=channel,
            role_mention=role_mention,
            embed=preview_embed
        )

        await interaction.response.send_message(
            content=f"👀 **ตัวอย่างประกาศ** (จะส่งไปที่ {channel.mention}" + (f" • แท็ก {role.mention}" if role else "") + "):",
            embed=preview_embed,
            view=view,
            ephemeral=True
        )

    # Listener แจกยศเมื่อกดอิโมจิ
    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent):
        if payload.user_id == self.bot.user.id or not payload.guild_id:
            return

        data = load_rr_data()
        entry = data.get(str(payload.message_id))
        if not entry:
            return

        emoji_str = str(payload.emoji)
        matched_role_id = None
        for item in entry.get("items", []):
            if item["emoji"] == emoji_str:
                matched_role_id = item["role_id"]
                break

        if not matched_role_id:
            return

        guild = self.bot.get_guild(payload.guild_id)
        if not guild:
            return

        member = payload.member or guild.get_member(payload.user_id)
        role = guild.get_role(matched_role_id)
        if member and role:
            try:
                await member.add_roles(role, reason="รับยศผ่านระบบ Reaction Role")
            except Exception:
                pass

    # Listener ถอดยศเมื่อเอารีแอ็กชันออก
    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload: discord.RawReactionActionEvent):
        if payload.user_id == self.bot.user.id or not payload.guild_id:
            return

        data = load_rr_data()
        entry = data.get(str(payload.message_id))
        if not entry:
            return

        emoji_str = str(payload.emoji)
        matched_role_id = None
        for item in entry.get("items", []):
            if item["emoji"] == emoji_str:
                matched_role_id = item["role_id"]
                break

        if not matched_role_id:
            return

        guild = self.bot.get_guild(payload.guild_id)
        if not guild:
            return

        member = guild.get_member(payload.user_id)
        role = guild.get_role(matched_role_id)
        if member and role:
            try:
                await member.remove_roles(role, reason="ถอดยศผ่านระบบ Reaction Role")
            except Exception:
                pass


async def setup(bot):
    await bot.add_cog(RolesAndAnnounce(bot))