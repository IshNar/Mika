package com.wangzan101.mika.cap.sandbox

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.wangzan101.mika.core.cap.sandbox.CommandResult
import com.wangzan101.mika.core.cap.sandbox.SANDBOX_PACKAGES
import com.wangzan101.mika.core.cap.sandbox.SandboxStatus
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.BeforeClass
import org.junit.Test
import org.junit.runner.RunWith

/** 真安装(解自带的运行环境,不联网);装好后在沙箱里跑 Python、Node 与 `mika`。 */
@RunWith(AndroidJUnit4::class)
class InstallDeviceTest {
    private val sb = AndroidSandbox(context, SandboxState.get(context))

    private fun sh(command: String): CommandResult =
        runBlocking { sb.run("install-test", listOf("/bin/sh", "-lc", command), null, 60_000) {} }

    @Test
    fun fullInstallThenPythonAndNode() {
        assertEquals(SandboxStatus.Ready(network = false), SandboxState.get(context).status.value)
        sh("python3 -c 'print(1+1)'").let { assertEquals(it.output, 0, it.exitCode); assertEquals("2", it.output.trim()) }
        sh("node -e 'console.log(2+2)'").let { assertEquals(it.output, 0, it.exitCode); assertEquals("4", it.output.trim()) }
        sh("mika info").let { r ->
            assertEquals(r.output, 0, r.exitCode)
            Json.parseToJsonElement(r.output.trim()).jsonObject // 是 JSON 对象
        }
    }

    /** The old Alpine 3.22 bundle uses apk-tools 2. Alpine 3.25 candidate
     * needs apk-tools 3; its actual PRoot DB writes and triggers are separate
     * release gates because apk-tools 3 failed on an earlier PRoot build. */
    @Test
    fun pinnedReleaseAndPackagesRecorded() {
        sh("cat /etc/alpine-release").let { assertEquals(it.output, BundledRuntime.VERSION.substringBefore('-'), it.output.trim()) }
        val expectedApkMajor = when {
            BundledRuntime.VERSION.startsWith("3.22.") -> "apk-tools 2."
            BundledRuntime.VERSION.startsWith("3.25.") -> "apk-tools 3."
            else -> error("Unreviewed bundled Alpine version: ${BundledRuntime.VERSION}")
        }
        sh("apk --version").let { assertEquals(it.output, 0, it.exitCode); assertTrue(it.output, it.output.startsWith(expectedApkMajor)) }
        if (BundledRuntime.VERSION.startsWith("3.25.")) {
            sh("test -f /usr/lib/python3.14/EXTERNALLY-MANAGED").let {
                assertEquals(it.output, 0, it.exitCode)
            }
        }
        sh("apk info -e ${SANDBOX_PACKAGES.joinToString(" ")} 2>/dev/null").let { r ->
            assertEquals(r.output, 0, r.exitCode)
            assertEquals(r.output, SANDBOX_PACKAGES.toSet(), r.output.lines().filter(String::isNotBlank).toSet())
        }
        // 联网关着时 apk 会在标准错误抱怨读不到软件源缓存,只看标准输出
        // 解包器不带扩展属性(设计如此),所以只差扩展属性的条目(代码 x)不算;内容、权限、属主有差仍然算
        sh("apk audit --system 2>/dev/null").let { r ->
            assertEquals(r.output, 0, r.exitCode)
            val drift = r.output.lines().map(String::trim).filter { it.isNotEmpty() && !it.startsWith("x ") }
            assertEquals(r.output, emptyList<String>(), drift)
        }
    }

    @Test
    fun localKoreanDocumentWorksWithNetworkOff() = runBlocking {
        val script = """
            from pathlib import Path
            import lxml.etree, cffi, cryptography
            from docx import Document
            target = Path("mjarvis-offline-dummy.docx")
            paragraph = "테스트 보고서: 로컬 문서 생성 성공"
            try:
                report = Document()
                report.add_paragraph(paragraph)
                report.save(target)
                assert Document(target).paragraphs[0].text == paragraph
                print("offline document round-trip ok")
            finally:
                target.unlink(missing_ok=True)
        """.trimIndent()
        val r = sb.run("install-test", listOf("python3", "-c", script), null, 60_000) {}
        assertEquals(r.output, 0, r.exitCode)
        assertEquals("offline document round-trip ok", r.output.trim())
        assertEquals(false, r.network)
    }

    @Test
    fun networkOffAfterInstall() {
        val r = sh("python3 -c 'import socket; socket.socket(socket.AF_INET, socket.SOCK_STREAM)'")
        assertNotEquals(r.output, 0, r.exitCode)
        assertTrue(r.output, r.output.contains("PermissionError") || r.output.contains("Permission denied"))
        assertEquals(false, r.network)
    }

    companion object {
        private val context get() = InstrumentationRegistry.getInstrumentation().targetContext

        @BeforeClass
        @JvmStatic
        fun install() {
            val state = SandboxState.get(context)
            state.networkAllowed = false
            val installer = RootfsInstaller.create(context)
            runBlocking {
                installer.reset()
                installer.install { _, _ -> }
            }
            assertEquals(InstallStep.Done, state.completedStep())
        }
    }
}
