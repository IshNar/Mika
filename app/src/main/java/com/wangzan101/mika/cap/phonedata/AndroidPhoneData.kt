package com.wangzan101.mika.cap.phonedata

import android.content.Context
import com.wangzan101.mika.core.cap.phonedata.PhoneDataPort
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.JsonObject

/** Phone data operations require permissions already granted through Android Settings. */
class AndroidPhoneData(
    context: Context,
    runner: () -> com.wangzan101.mika.core.device.shell.ShellCommandRunner?,
    helper: () -> com.wangzan101.mika.shell.IMikaShell?,
) : PhoneDataPort {
    private val app = context.applicationContext
    private val shell = ShellBroker(app, runner, helper)
    private val comms = CommsData(app, shell)
    private val calendar = CalendarData(app)
    private val health = HealthData(app)
    private val device = DeviceData(app, shell)
    private val notices = NotificationData(app, shell)
    private val audio = SystemAudioData(app, shell)

    private fun accessFor(kind: String): Access = when {
        kind.startsWith("sms") -> Access.Sms
        kind.startsWith("call_log") -> Access.CallLog
        kind.startsWith("contact") -> Access.Contacts
        kind.startsWith("calendar") -> Access.Calendar
        kind.startsWith("health") -> Access.Health
        kind == "media" -> Access.Media
        kind == "location" -> Access.Location
        kind == "app_usage" || kind == "app_storage" -> Access.Usage
        kind == "apps" -> Access.Apps
        kind == "device_status" -> Access.Phone
        kind == "system_setting" -> Access.Settings
        else -> Access.None
    }

    private suspend fun run(kind: String, block: suspend () -> JsonObject): JsonObject = withContext(Dispatchers.IO) {
        val access = accessFor(kind)
        if (!shell.ensure(access)) throw SecurityException("Grant the required permission in Android Settings first.")
        ensureActive()
        block()
    }

    override suspend fun read(kind: String, args: JsonObject): JsonObject = run(kind) {
        when (kind) {
            "sms", "sms_code", "sms_thread" -> failResult("blocked_sensitive", "Open and read messages yourself; verification codes must stay outside mJarvis.")
            "call_log" -> comms.calls(args)
            "contacts" -> comms.contacts(args)
            "contact" -> comms.contact(args)
            "calendar" -> calendar.search(args)
            "health" -> health.read(args)
            "media" -> device.media(args)
            "clipboard" -> device.clipboard()
            "device_status" -> device.status()
            "location" -> device.location()
            "app_usage" -> device.usage(args)
            "app_storage" -> device.storage(args)
            "apps" -> device.apps(args)
            "system_setting" -> device.settingRead(args)
            "notifications" -> notices.read(args)
            "system_audio" -> audio.record(args)
            else -> failResult("bad_kind", "Unknown kind $kind.")
        }
    }

    override suspend fun write(kind: String, args: JsonObject): JsonObject = run(kind) {
        when (kind) {
            "sms_insert", "sms_mark_read", "sms_delete" -> failResult("blocked_sensitive", "SMS database modification is disabled.")
            "call_log_delete" -> comms.callDelete(args)
            "contact_save" -> comms.contactSave(args)
            "contact_delete" -> comms.contactDelete(args)
            "calendar_save" -> calendar.save(args)
            "calendar_delete" -> calendar.delete(args)
            "health_write" -> health.write(args)
            "clipboard" -> device.clipboardWrite(args)
            "system_setting" -> failResult("blocked_sensitive", "Change advanced system settings yourself.")
            "toggle" -> device.toggle(args)
            "app" -> if (args.s("op") in setOf("grant", "revoke"))
                failResult("blocked_sensitive", "Change app permissions yourself.")
            else device.app(args)
            "screen" -> device.screen(args)
            else -> failResult("bad_kind", "Unknown kind $kind.")
        }
    }

    override suspend fun sendSms(to: String, text: String, sim: String?): JsonObject = run("sms_send") { comms.send(to, text, sim) }

    /** 相册里一项的 uri 和显示名,与读媒体同一项权限;找不到抛异常。 */
    suspend fun mediaSource(id: String): Pair<android.net.Uri, String> = withContext(Dispatchers.IO) {
        if (!shell.ensure(Access.Media)) throw SecurityException("Grant media permissions in Android Settings first.")
        device.mediaSource(id) ?: throw IllegalArgumentException("No media item $id; use an id from phone_data_read kind=media.")
    }

    /** 内置助手连上时一次补齐([PhoneDataAutoGrant]):返回没授上的权限。 */
    suspend fun grantAll(): List<String> = withContext(Dispatchers.IO) { shell.ensureAll() }

    /** 设置页显示:每组是否已有全部权限。 */
    fun status(): Map<String, Boolean> = Access.entries.filter { it != Access.None }.associate { a -> a.name to shell.permissionsOf(a).all(shell::has) }
}
