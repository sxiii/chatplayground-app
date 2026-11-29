package com.chatplayground.app

import android.net.http.SslError
import android.webkit.SslErrorHandler
import io.mockk.every
import io.mockk.mockk
import io.mockk.verify
import org.junit.Test
import org.junit.runner.RunWith
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner

/**
 * Asserts that the SSL error handling policy is secure: it must cancel the
 * request on any SSL error, never proceeding with an insecure connection.
 *
 * Runs on the suite-wide SDK from `app/src/test/resources/robolectric.properties`
 * (26).
 */
@RunWith(RobolectricTestRunner::class)
class MainActivitySslErrorTest {
    private fun sslError(): SslError {
        return mockk {
            every { primaryError } returns -1
            every { url } returns "https://chatplayground.ai"
        }
    }

    @Test
    fun sslErrorPolicyCancelsConnectionAndNeverProceeds() {
        val activity = Robolectric.buildActivity(MainActivity::class.java).create().get()
        val webView = activity.getWebView()
        val client = webView.webViewClient

        val handler = mockk<SslErrorHandler>(relaxed = true)
        client.onReceivedSslError(webView, handler, sslError())

        verify { handler.cancel() }
        verify(exactly = 0) { handler.proceed() }
    }

    @Test
    fun sslErrorDecisionRecordsCancelled() {
        val activity = Robolectric.buildActivity(MainActivity::class.java).create().get()
        val webView = activity.getWebView()
        val client = webView.webViewClient

        val handler = mockk<SslErrorHandler>(relaxed = true)
        client.onReceivedSslError(webView, handler, sslError())

        assertEquals(1, activity.sslErrorDecisions.size)
        val decision = activity.sslErrorDecisions.single()
        assertTrue(decision.cancelled)
        assertEquals(-1, decision.primaryError)
        assertEquals("https://chatplayground.ai", decision.url)
    }
}
