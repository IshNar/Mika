package com.wangzan101.mika.mcp

import com.wangzan101.mika.cap.sandbox.BundledRuntime
import com.wangzan101.mika.core.cap.mcp.McpPackageSpec
import com.wangzan101.mika.core.cap.sandbox.SandboxPort
import com.wangzan101.mika.core.workspace.SandboxError
import com.wangzan101.mika.core.workspace.SandboxPaths
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/**
 * stdio 包的安装与缓存:安装到工作区受控缓存,返回安装后可执行文件所在目录的 argv 前缀,
 * 不执行 MCP 服务本身。调用方把前缀与预设声明的 argv 拼成最终命令。
 *
 * 安全:未确认或未缓存时不下载;安装只在 [confirmed] 时进行;成功后原子写入成功标记,中断/失败不留标记、
 * 可重试;秘密只经 Task 5 的环境变量进进程,绝不进入这里生成的 argv。
 */
interface McpPackageProvisioner {
    /**
     * 确保 [spec] 已装进共享包缓存的 [workspace] 视图,返回 argv 前缀(单元素:可执行文件目录,如
     * `/opt/mika/mcp-cache/<runtime>/npm-<名>-<版本>/node_modules/.bin`)。未缓存且 [confirmed] 为 false 时抛
     * `mcp_package_consent`;下载/安装失败抛可重试的 `mcp_package_install_failed`。
     */
    suspend fun prepare(workspace: String, spec: McpPackageSpec, confirmed: Boolean): List<String>
}

class McpPackageManager private constructor(
    private val port: SandboxPort,
    private val networkAllowed: () -> Boolean,
    private val runtimeVersion: String,
) : McpPackageProvisioner {
    constructor(port: SandboxPort, networkAllowed: () -> Boolean = { port.networkAllowed() }) :
        this(port, networkAllowed, BundledRuntime.VERSION)

    internal constructor(port: SandboxPort, runtimeVersion: String) :
        this(port, { port.networkAllowed() }, runtimeVersion)

    private val installLock = Mutex()

    override suspend fun prepare(workspace: String, spec: McpPackageSpec, confirmed: Boolean): List<String> = installLock.withLock {
        requireSupported(spec)
        val cache = cacheDir(spec)
        val marker = "$cache/.ok"
        if (probe(workspace, listOf("test", "-f", marker))) return@withLock prefix(spec, cache)
        if (!confirmed) throw consentError(spec)
        if (!networkAllowed()) {
            throw SandboxError("mcp_package_network", "The sandbox has no network access, so this package cannot be installed. Turn on network access and try again.", recoverable = true)
        }
        // Never repair a partial Python install in place. Its console scripts may
        // contain absolute interpreter paths, so create the environment at its final path.
        if (spec.ecosystem == "pypi") {
            checkedRun(workspace, spec, listOf("rm", "-rf", cache), CLEANUP_TIMEOUT_MS)
            checkedRun(workspace, spec, listOf("python3", "-m", "venv", "--without-pip", cache), INSTALL_TIMEOUT_MS)
        }
        checkedRun(workspace, spec, installArgv(spec, cache), INSTALL_TIMEOUT_MS)
        checkedRun(workspace, spec, listOf("mkdir", "-p", cache), CLEANUP_TIMEOUT_MS)
        checkedRun(workspace, spec, listOf("touch", marker), CLEANUP_TIMEOUT_MS)
        prefix(spec, cache)
    }

    private suspend fun checkedRun(workspace: String, spec: McpPackageSpec, argv: List<String>, timeout: Long) {
        val result = port.run(workspace, argv, null, timeout) { }
        if (result.exitCode != 0 || result.timedOut || result.killedBySystem) {
            runCatching { port.run(workspace, listOf("rm", "-rf", cacheDir(spec)), null, CLEANUP_TIMEOUT_MS) {} }
            throw SandboxError(
                "mcp_package_install_failed",
                "Installing ${spec.name} ${spec.version} failed: " + result.output.trim().takeLast(400),
                recoverable = true,
            )
        }
    }

    private suspend fun probe(workspace: String, argv: List<String>): Boolean {
        val result = port.run(workspace, argv, null, PROBE_TIMEOUT_MS) {}
        return result.exitCode == 0 && !result.timedOut && !result.killedBySystem
    }

    private fun prefix(spec: McpPackageSpec, cache: String): List<String> = when (spec.ecosystem) {
        "npm" -> listOf("$cache/node_modules/.bin")
        "pypi" -> listOf("$cache/bin")
        else -> emptyList()
    }

    private fun installArgv(spec: McpPackageSpec, cache: String): List<String> = when (spec.ecosystem) {
        "npm" -> listOf("npm", "install", "${spec.name}@${spec.version}", "--ignore-scripts", "--no-audit", "--no-fund", "--no-save", "--prefix", cache)
        "pypi" -> listOf("python3", "-m", "pip", "--python", "$cache/bin/python", "install", "${spec.name}==${spec.version}", "--only-binary=:all:")
        else -> emptyList()
    }

    private fun requireSupported(spec: McpPackageSpec) {
        if (spec.ecosystem !in setOf("npm", "pypi")) {
            throw SandboxError("mcp_package_unsupported", "Packages from ${spec.ecosystem} are not supported for stdio servers.", recoverable = false)
        }
    }

    private fun consentError(spec: McpPackageSpec): SandboxError = SandboxError(
        "mcp_package_consent",
        "This stdio server needs to install ${spec.name} ${spec.version} from ${spec.source}. Confirm to download and install it.",
        recoverable = true,
    )

    private fun cacheDir(spec: McpPackageSpec): String {
        require(spec.version.matches(Regex("[0-9][A-Za-z0-9.+-]*"))) { "Invalid package version" }
        val safe = spec.name.map { if (it.isLetterOrDigit() || it == '.' || it == '-' || it == '_') it else '_' }.joinToString("")
        // Caches survive rootfs upgrades, but their installed ABI/interpreter may not.
        val runtime = runtimeVersion
        require(runtime.matches(Regex("[A-Za-z0-9][A-Za-z0-9.-]*"))) { "Invalid bundled runtime version" }
        // The previous prefix-only cache can contain scripts bound to system Python.
        val layout = if (spec.ecosystem == "pypi") "pypi-venv-v1" else spec.ecosystem
        return "${SandboxPaths.MCP_CACHE}/$runtime/$layout-$safe-${spec.version}"
    }

    private companion object {
        const val PROBE_TIMEOUT_MS = 15_000L
        const val CLEANUP_TIMEOUT_MS = 30_000L
        const val INSTALL_TIMEOUT_MS = 5 * 60_000L
    }
}
