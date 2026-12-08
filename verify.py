"""
verify.py — التوثيق بالرياكشن (وحدة داخل بوت الكنترول bot.py)
==============================================================
العضو يضغط الإيموجي تحت رسالة التوثيق ← ياخذ رول التفعيل.
لو شال الرياكشن ← يروح منه الرول.
والبوت نفسه يحط الإيموجي على الرسالة أول ما يشتغل (عشان يكون جاهز للضغط).

الربط داخل bot.py (نفس طريقة البنك):
    import verify
    verify.setup_verify(bot)

ملاحظات:
  - الوحدة ما تعدّل أي event موجود بـ bot.py: تسجل listeners إضافية بس (add_listener) فما تتعارض مع شي.
  - مستقلة بالكامل: ما تستورد شي من bot.py.
  - صلاحيات البوت المطلوبة: Manage Roles + Add Reactions + Read Message History + View Channel بروم التوثيق،
    ورول البوت لازم يكون فوق رول التفعيل بترتيب الرتب.
  - لو البوت كان طافي وقت ما أحد ضغط الرياكشن، أول ما يشتغل يعطي الرول لكل اللي ضاغطين وما أخذوه.
    (ما يسحب رول من أحد وقت التشغيل، السحب بس لما أحد يشيل الرياكشن وهو شغال).
"""

import asyncio

import discord

# ===================== الإعدادات =====================
VERIFY_CHANNEL_ID = 1579578618953207948     # روم رسالة التوثيق
VERIFY_MESSAGE_ID = 1579833555142574191     # رسالة التوثيق
VERIFY_EMOJI_ID = 1579833065079963748       # آيدي الإيموجي
VERIFY_ROLE_ID = 1538314143013146624        # رول التفعيل
VERIFY_EMOJI_FALLBACK_NAME = "verify"       # اسم احتياطي لو البوت ما لقى الإيموجي بكاش السيرفرات

_synced = False


def _get_emoji(bot):
    """الإيموجي من السيرفرات اللي فيها البوت، ولو ما لقاه يستخدم نسخة بالآيدي."""
    emoji = bot.get_emoji(VERIFY_EMOJI_ID)
    if emoji is not None:
        return emoji
    return discord.PartialEmoji(name=VERIFY_EMOJI_FALLBACK_NAME, id=VERIFY_EMOJI_ID)


def _is_verify_reaction(payload) -> bool:
    return payload.message_id == VERIFY_MESSAGE_ID and getattr(payload.emoji, "id", None) == VERIFY_EMOJI_ID


async def _get_member(guild: discord.Guild, user_id: int):
    member = guild.get_member(user_id)
    if member is None:
        try:
            member = await guild.fetch_member(user_id)
        except (discord.NotFound, discord.HTTPException):
            return None
    return member


async def _give_role(member: discord.Member, role: discord.Role, reason: str) -> bool:
    """يعطي الرول بدون ما يتعطل لو فيه خطأ صلاحيات. يرجع True لو انعطى."""
    try:
        await member.add_roles(role, reason=reason)
        return True
    except discord.Forbidden:
        print("[توثيق] ❌ ما أقدر أعطي الرول: تأكد إن رول البوت فوق رول التفعيل وإن عنده Manage Roles")
    except discord.HTTPException as e:
        print(f"[توثيق] ⚠️ فشل إعطاء الرول: {e}")
    return False


async def _take_role(member: discord.Member, role: discord.Role, reason: str) -> bool:
    try:
        await member.remove_roles(role, reason=reason)
        return True
    except discord.Forbidden:
        print("[توثيق] ❌ ما أقدر أسحب الرول: تأكد إن رول البوت فوق رول التفعيل وإن عنده Manage Roles")
    except discord.HTTPException as e:
        print(f"[توثيق] ⚠️ فشل سحب الرول: {e}")
    return False


async def _handle_reaction(bot, payload, added: bool) -> None:
    if payload.guild_id is None or payload.user_id == bot.user.id:
        return
    guild = bot.get_guild(payload.guild_id)
    if guild is None:
        return
    role = guild.get_role(VERIFY_ROLE_ID)
    if role is None:
        print(f"[توثيق] ⚠️ ما لقيت رول التفعيل بالآيدي {VERIFY_ROLE_ID}")
        return
    member = payload.member if (added and payload.member is not None) else await _get_member(guild, payload.user_id)
    if member is None or member.bot:
        return
    if added:
        if role not in member.roles:
            await _give_role(member, role, "توثيق بالرياكشن")
    else:
        if role in member.roles:
            await _take_role(member, role, "شال رياكشن التوثيق")


async def _prepare(bot) -> None:
    """يحط الإيموجي على رسالة التوثيق، ويعطي الرول لأي أحد ضاغط وما أخذه (لو كان البوت طافي)."""
    global _synced
    try:
        channel = bot.get_channel(VERIFY_CHANNEL_ID) or await bot.fetch_channel(VERIFY_CHANNEL_ID)
        message = await channel.fetch_message(VERIFY_MESSAGE_ID)
    except (discord.NotFound, discord.Forbidden, discord.HTTPException) as e:
        print(f"[توثيق] ⚠️ ما قدرت أوصل لرسالة التوثيق (تأكد من الآيدي والصلاحيات): {e}")
        return

    try:
        await message.add_reaction(_get_emoji(bot))
    except discord.HTTPException as e:
        print(f"[توثيق] ⚠️ ما قدرت أحط الإيموجي على الرسالة: {e}")

    if _synced or message.guild is None:
        return
    _synced = True
    role = message.guild.get_role(VERIFY_ROLE_ID)
    if role is None:
        print(f"[توثيق] ⚠️ ما لقيت رول التفعيل بالآيدي {VERIFY_ROLE_ID}")
        return
    try:
        message = await channel.fetch_message(VERIFY_MESSAGE_ID)   # نحدّث الرياكشنات بعد ما حطينا الإيموجي
        granted = 0
        for reaction in message.reactions:
            if getattr(reaction.emoji, "id", None) != VERIFY_EMOJI_ID:
                continue
            async for user in reaction.users():
                if user.bot:
                    continue
                member = await _get_member(message.guild, user.id)
                if member is not None and role not in member.roles:
                    if await _give_role(member, role, "توثيق بالرياكشن (مزامنة)"):
                        granted += 1
                        await asyncio.sleep(0.5)   # عشان ما نضغط على ديسكورد
        if granted:
            print(f"[توثيق] ✅ أعطيت الرول لـ {granted} عضو كانوا ضاغطين والبوت طافي")
    except (discord.Forbidden, discord.HTTPException) as e:
        print(f"[توثيق] ⚠️ فشلت مزامنة اللي ضاغطين: {e}")


# ============================================================
# الربط مع بوت الكنترول
# ============================================================
def setup_verify(bot) -> None:
    """يسجل listeners إضافية للرياكشن (ما يلغي أي event موجود بـ bot.py)."""

    async def _on_raw_reaction_add(payload):
        if _is_verify_reaction(payload):
            await _handle_reaction(bot, payload, True)

    async def _on_raw_reaction_remove(payload):
        if _is_verify_reaction(payload):
            await _handle_reaction(bot, payload, False)

    async def _on_ready():
        await _prepare(bot)

    bot.add_listener(_on_raw_reaction_add, "on_raw_reaction_add")
    bot.add_listener(_on_raw_reaction_remove, "on_raw_reaction_remove")
    bot.add_listener(_on_ready, "on_ready")

    if bot.is_ready():   # لو انربط بعد ما البوت جاهز
        asyncio.ensure_future(_prepare(bot))
    print("[توثيق] ✅ تم تحميل نظام التوثيق بالرياكشن")
