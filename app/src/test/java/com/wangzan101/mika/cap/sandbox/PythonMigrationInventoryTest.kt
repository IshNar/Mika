package com.wangzan101.mika.cap.sandbox

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.io.IOException

class PythonMigrationInventoryTest {
    @get:Rule val tmp = TemporaryFolder()

    private fun distribution(root: File, python: String, directory: String,
                             name: String, version: String, installer: String?) {
        val dist = File(root, "usr/lib/$python/site-packages/$directory.dist-info")
        dist.mkdirs()
        File(dist, "METADATA").writeText("Metadata-Version: 2.1\nName: $name\nVersion: $version\n\n")
        if (installer != null) File(dist, "INSTALLER").writeText("$installer\n")
    }

    @Test fun onlyMissingPipInstalledVersionsAreRecorded() {
        val old = tmp.newFolder("old")
        val fresh = tmp.newFolder("fresh")
        distribution(old, "python3.12", "extra_tool-1.0", "Extra_Tool", "1.0", "pip")
        distribution(old, "python3.12", "docx-0.9", "python-docx", "0.9", "pip")
        distribution(old, "python3.12", "same-1.0", "same", "1.0", "pip")
        distribution(old, "python3.12", "apk_owned-1.0", "apk-owned", "1.0", null)
        distribution(fresh, "python3.14", "python_docx-1.2", "python-docx", "1.2", "pip")
        distribution(fresh, "python3.14", "same-1.0", "same", "1.0", null)
        assertEquals(listOf("extra-tool==1.0", "python-docx==0.9"),
            PythonMigrationInventory.missingLegacyPip(old, fresh, JVM_GATE))
    }

    @Test fun malformedPipMetadataDoesNotSilentlyDiscardIntent() {
        val old = tmp.newFolder("old")
        val fresh = tmp.newFolder("fresh")
        distribution(old, "python3.12", "extra-1.0", "extra", "invalid value", "pip")
        assertThrows(IOException::class.java) {
            PythonMigrationInventory.missingLegacyPip(old, fresh, JVM_GATE)
        }
    }
}
