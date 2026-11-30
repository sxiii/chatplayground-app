package com.chatplayground.app

import android.net.http.SslError
import android.webkit.SslErrorHandler
import io.mockk.every
import io.mockk.mockk
import io.mockk.verify
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.shadows.ShadowLog

/**
 * Asserts that the SSL error handling policy is secure: it must cancel the
 * request on any SSL error, never proceeding with an insecure connection.
 *
 * Runs on the suite-wide SDK from `app/src/test/resources/robolectric.properties`
 * (26).
 */
@RunWith(RobolectricTestRunner::class)
class MainActivitySslErrorTest {
    private fun sslError(url: String = "https://chatplayground.ai"): SslError {
        val error = mockk<SslError>(relaxed = true)
        every { error.primaryError } returns -1
        every { error.url } returns url
        return error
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

    @Test
    fun sslErrorLogsErrorLevelWithSanitizedUrl() {
        ShadowLog.reset()
        try {
            val activity = Robolectric.buildActivity(MainActivity::class.java).create().get()
            val webView = activity.getWebView()
            val client = webView.webViewClient

            val handler = mockk<SslErrorHandler>(relaxed = true)
            client.onReceivedSslError(
                webView,
                handler,
                sslError(url = "https://chatplayground.ai/page?secret=token"),
            )

            assertTrue(
                "SSL error must be logged at error level",
                ShadowLog.getLogsForTag("SSL_ERROR").isNotEmpty(),
            )
            val logged = ShadowLog.getLogsForTag("SSL_ERROR").first().msg
            assertTrue(
                "Logged URL must strip query parameters",
                logged.contains("https://chatplayground.ai/page"),
            )
            assertFalse(
                "Logged URL must not expose query parameters",
                logged.contains("secret=token"),
            )
            assertTrue(
                "Logged message must contain primary error code",
                logged.contains("-1"),
            )
        } finally {
            ShadowLog.reset()
        }
    }
}
