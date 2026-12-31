package com.wangzan101.mika.about

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

class UpdateMirrorStoreTest {
    @get:Rule val tmp = TemporaryFolder()
    private fun file() = File(tmp.root, UpdateMirrorStore.FILE)
    private fun store() = UpdateMirrorStore(file()).apply { ensureLoaded() }

    @Test fun defaultsAndImportedMirrorSettingsCannotEnableNetworkMirrors() {
        val fresh = store()
        assertTrue(fresh.mirrors.value.isEmpty())
        assertFalse(fresh.enabled.value)
        assertFalse(fresh.snapshot().enabled)
        file().writeText("""{"enabled":true,"mirrors":[{"id":"1","name":"Mirror","prefix":"https://mirror.example.test/"}]}""")
        val imported = store()
        assertFalse(imported.enabled.value)
        assertFalse(imported.snapshot().enabled)
        imported.setEnabled(true)
        assertFalse(imported.snapshot().enabled)
        assertFalse(store().enabled.value)
    }

    @Test fun rejectsMalformedMirrorAndNeverReturnsNetworkCandidates() {
        val s = store()
        assertEquals(UpdateMirrorError.InvalidPrefix, s.add("Bad", "http://bad.example.test/"))
        assertNull(s.add("One", "https://mirror.example.test/"))
        assertFalse(s.snapshot().enabled)
        assertTrue(s.snapshot().mirrors.isEmpty())
    }
}
