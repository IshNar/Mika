package com.wangzan101.mika

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.w3c.dom.Document
import org.w3c.dom.Element
import java.io.File
import javax.xml.parsers.DocumentBuilderFactory

/** mJarvis only trusts system CAs and permits cleartext for direct loopback endpoints.
 * A custom CA or LAN HTTP endpoint needs its own reviewed, explicit opt-in path.
 */
class NetworkSecurityConfigTest {

    private fun config(): Document {
        val file = File("src/main/res/xml/network_security_config.xml")
        assertTrue("network security config not found from ${File(".").absolutePath}", file.exists())
        return DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(file)
    }

    private fun baseConfig(doc: Document): Element {
        val configs = doc.getElementsByTagName("base-config")
        assertEquals("expected exactly one base-config", 1, configs.length)
        return configs.item(0) as Element
    }

    @Test
    fun cleartextDeniedByDefaultWithExactLoopbackExceptions() {
        val doc = config()
        assertEquals("false", baseConfig(doc).getAttribute("cleartextTrafficPermitted"))
        val configs = doc.getElementsByTagName("domain-config")
        assertEquals("one explicit loopback-only exception", 1, configs.length)
        val loopback = configs.item(0) as Element
        assertEquals("true", loopback.getAttribute("cleartextTrafficPermitted"))
        val domains = loopback.getElementsByTagName("domain")
        val names = (0 until domains.length).map {
            val domain = domains.item(it) as Element
            assertEquals("false", domain.getAttribute("includeSubdomains"))
            domain.textContent.trim()
        }
        assertEquals(3, names.size)
        assertEquals(setOf("localhost", "127.0.0.1", "::1"), names.toSet())
        assertEquals(3, doc.getElementsByTagName("domain").length)
    }

    @Test
    fun onlySystemCertificatesAreTrustedEvenInDebugConfig() {
        val doc = config()
        val base = baseConfig(doc)
        val anchors = base.getElementsByTagName("certificates")
        assertEquals(1, anchors.length)
        assertEquals("system", (anchors.item(0) as Element).getAttribute("src"))
        assertEquals("no additional trust anchors", 1, doc.getElementsByTagName("certificates").length)
        assertEquals("no debug trust override", 0, doc.getElementsByTagName("debug-overrides").length)
    }
}
