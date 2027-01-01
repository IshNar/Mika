package com.wangzan101.mika.cap.sandbox

import com.wangzan101.mika.core.workspace.SandboxError
import com.wangzan101.mika.core.workspace.WorkspaceFileGate
import java.io.File
import java.io.IOException

/**
 * Preserve the intent of legacy system-pip installs before replacing the guest
 * rootfs. Never copy or execute an old environment, resolve packages, or enable
 * networking here. A version changed by pip also needs owner review.
 */
internal object PythonMigrationInventory {
    private val pythonDirectory = Regex("python3\\.\\d+")
    private val distributionDirectory = Regex("[A-Za-z0-9][A-Za-z0-9_.!+-]*\\.dist-info")
    private val namePattern = Regex("[A-Za-z0-9][A-Za-z0-9_.-]*")
    private val versionPattern = Regex("[A-Za-z0-9][A-Za-z0-9_.!+-]*")
    private val separators = Regex("[-_.]+")
    private const val MAX_METADATA = 64 * 1024

    private data class Distribution(val name: String, val version: String, val pip: Boolean) {
        val identity get() = "${name}==${version}"
    }

    fun missingLegacyPip(old: File, fresh: File, gate: WorkspaceFileGate): List<String> {
        val bundled = distributions(fresh, gate, onlyPip = false).map { it.identity }.toSet()
        return distributions(old, gate, onlyPip = true)
            .filterNot { it.identity in bundled }.map { it.identity }.distinct().sorted()
    }

    private fun distributions(root: File, gate: WorkspaceFileGate, onlyPip: Boolean): List<Distribution> =
        gate.list(root, "usr/lib").filter(pythonDirectory::matches).sorted().flatMap { python ->
            val site = "usr/lib/$python/site-packages"
            gate.list(root, site).filter(distributionDirectory::matches).sorted().mapNotNull { directory ->
                val dist = "$site/$directory"
                val pip = read(gate, root, "$dist/INSTALLER", 128)?.trim() == "pip"
                if (onlyPip && !pip) return@mapNotNull null
                val metadata = read(gate, root, "$dist/METADATA", MAX_METADATA)
                    ?: throw IOException("Python package metadata is missing; the previous runtime was not replaced.")
                val headers = metadata.lineSequence().takeWhile { it.isNotBlank() }.toList()
                val rawName = headers.firstOrNull { it.startsWith("Name: ") }?.removePrefix("Name: ")?.trim()
                val version = headers.firstOrNull { it.startsWith("Version: ") }?.removePrefix("Version: ")?.trim()
                if (rawName == null || version == null || !namePattern.matches(rawName) || !versionPattern.matches(version)) {
                    throw IOException("Python package metadata is invalid; the previous runtime was not replaced.")
                }
                Distribution(rawName.lowercase().replace(separators, "-"), version, pip)
            }
        }

    /** Gate opens only ordinary single-link files and never follows an untrusted path outside its root. */
    private fun read(gate: WorkspaceFileGate, root: File, rel: String, limit: Int): String? =
        try {
            gate.openRead(root, rel).use { String(it.read(0, minOf(it.size, limit.toLong()).toInt()), Charsets.UTF_8) }
        } catch (e: SandboxError) {
            if (e.code == WorkspaceFileGate.FILE_NOT_FOUND) null else throw e
        }
}
