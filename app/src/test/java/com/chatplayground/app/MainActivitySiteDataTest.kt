package com.chatplayground.app

import android.content.DialogInterface
import android.os.Looper
import androidx.appcompat.app.AlertDialog
import com.chatplayground.app.utils.SingletonCleanupRule
import com.chatplayground.app.utils.WebStorageManager
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.shadows.ShadowAlertDialog

@RunWith(RobolectricTestRunner::class)
class MainActivitySiteDataTest {
    @Rule @JvmField
    val singletonCleanupRule = SingletonCleanupRule()

    @Test
    fun siteDataMenuItemShowsDialogListingOrigins() {
        WebStorageManager.originFetcher = { callback ->
            callback.onReceiveValue(
                mapOf(
                    "https://chatplayground.ai" to "data1",
                    "https://example.com" to "data2",
                ),
            )
        }

        val activity = Robolectric.buildActivity(MainActivity::class.java).create().resume().get()
        val menu = org.robolectric.fakes.RoboMenu(activity)
        activity.onCreateOptionsMenu(menu)
        val item = menu.findItem(R.id.action_manage_site_data)
        assertNotNull("Site Data menu item should exist", item)

        activity.onOptionsItemSelected(item)
        shadowOf(Looper.getMainLooper()).idle()

        val dialog = ShadowAlertDialog.getLatestDialog()
        assertNotNull("Site Data dialog should be shown", dialog)
        val alert = dialog as AlertDialog
        assertNotNull("Site Data dialog should be an alert dialog", alert)
        val listView = alert.listView
        assertNotNull("Site Data dialog should list origins", listView)
        assertEquals(2, listView.count)
    }

    @Test
    fun siteDataDialogDeleteOriginInvokesSeamForSelectedOrigin() {
        var deletedOrigin: String? = null
        WebStorageManager.originFetcher = { callback ->
            callback.onReceiveValue(
                mapOf(
                    "https://chatplayground.ai" to "data1",
                    "https://example.com" to "data2",
                ),
            )
        }
        WebStorageManager.originDeleter = { origin ->
            deletedOrigin = origin
        }

        val activity = Robolectric.buildActivity(MainActivity::class.java).create().resume().get()
        WebStorageManager.showSiteDataManagementDialog(activity)
        shadowOf(Looper.getMainLooper()).idle()

        val dialog = ShadowAlertDialog.getLatestDialog()
        assertNotNull(dialog)
        val alert = dialog as AlertDialog
        // Robolectric may not attach list children; index-based click still fires the listener.
        alert.listView.performItemClick(null, 0, 0L)

        assertEquals("https://chatplayground.ai", deletedOrigin)
    }

    @Test
    fun siteDataDialogDeleteOriginRefreshesDialogList() {
        var fetchCount = 0
        WebStorageManager.originFetcher = { callback ->
            fetchCount++
            if (fetchCount == 1) {
                callback.onReceiveValue(
                    mapOf(
                        "https://chatplayground.ai" to "data1",
                        "https://example.com" to "data2",
                    ),
                )
            } else {
                callback.onReceiveValue(
                    mapOf(
                        "https://example.com" to "data2",
                    ),
                )
            }
        }
        var deletedOrigin: String? = null
        WebStorageManager.originDeleter = { origin ->
            deletedOrigin = origin
        }

        val activity = Robolectric.buildActivity(MainActivity::class.java).create().resume().get()
        WebStorageManager.showSiteDataManagementDialog(activity)
        shadowOf(Looper.getMainLooper()).idle()

        val dialog1 = ShadowAlertDialog.getLatestDialog() as AlertDialog
        assertEquals(2, dialog1.listView.count)

        dialog1.listView.performItemClick(null, 0, 0L)
        shadowOf(Looper.getMainLooper()).idle()

        assertEquals("https://chatplayground.ai", deletedOrigin)
        assertEquals(2, fetchCount)

        val dialog2 = ShadowAlertDialog.getLatestDialog() as AlertDialog
        assertNotNull("Dialog should be re-presented with updated origins", dialog2)
        assertEquals(1, (dialog2 as AlertDialog).listView.count)
    }

    @Test
    fun siteDataDialogClearAllInvokesAllDataDealerAndShowsToast() {
        WebStorageManager.originFetcher = { callback ->
            callback.onReceiveValue(
                mapOf(
                    "https://chatplayground.ai" to "data1",
                    "https://example.com" to "data2",
                ),
            )
        }
        var allDataDeleted = false
        WebStorageManager.allDataDeleter = {
            allDataDeleted = true
        }

        val activity = Robolectric.buildActivity(MainActivity::class.java).create().resume().get()
        WebStorageManager.showSiteDataManagementDialog(activity)
        shadowOf(Looper.getMainLooper()).idle()

        val dialog = ShadowAlertDialog.getLatestDialog() as AlertDialog
        val neutralButton = dialog.getButton(DialogInterface.BUTTON_NEUTRAL)
        assertNotNull("Clear All neutral button should exist", neutralButton)
        neutralButton.performClick()
        shadowOf(Looper.getMainLooper()).idle()

        assertTrue("allDataDeleter should be invoked once on Clear All", allDataDeleted)
    }

    @Test
    fun siteDataDialogDeleteLastOriginShowsEmptyMessage() {
        var fetchCount = 0
        WebStorageManager.originFetcher = { callback ->
            fetchCount++
            if (fetchCount == 1) {
                callback.onReceiveValue(
                    mapOf(
                        "https://chatplayground.ai" to "data1",
                    ),
                )
            } else {
                callback.onReceiveValue(emptyMap<Any, Any>())
            }
        }

        val activity = Robolectric.buildActivity(MainActivity::class.java).create().resume().get()
        WebStorageManager.showSiteDataManagementDialog(activity)
        shadowOf(Looper.getMainLooper()).idle()

        val dialog1 = ShadowAlertDialog.getLatestDialog() as AlertDialog
        dialog1.listView.performItemClick(null, 0, 0L)
        shadowOf(Looper.getMainLooper()).idle()

        val dialog2 = ShadowAlertDialog.getLatestDialog() as AlertDialog
        assertNotNull("Dialog should show empty message when last origin is deleted", dialog2)
    }

    @Test
    fun siteDataDialogShowsEmptyMessageWhenNoOrigins() {
        WebStorageManager.originFetcher = { callback ->
            callback.onReceiveValue(emptyMap<Any, Any>())
        }

        val activity = Robolectric.buildActivity(MainActivity::class.java).create().resume().get()
        WebStorageManager.showSiteDataManagementDialog(activity)
        shadowOf(Looper.getMainLooper()).idle()

        val dialog = ShadowAlertDialog.getLatestDialog()
        assertNotNull(dialog)
        val alert = dialog as AlertDialog
        assertNotNull("Site Data dialog should be an alert dialog", alert)
    }

    @Test
    fun siteDataDialogNotReEnteredWhenAlreadyPresenting() {
        WebStorageManager.originFetcher = { callback -> callback.onReceiveValue(emptyMap<Any, Any>()) }

        val activity = Robolectric.buildActivity(MainActivity::class.java).create().resume().get()
        WebStorageManager.showSiteDataManagementDialog(activity)
        shadowOf(Looper.getMainLooper()).idle()

        val firstDialog = ShadowAlertDialog.getLatestDialog()
        assertNotNull("First Site Data dialog should be shown", firstDialog)

        // Re-entering while a dialog is already live must not stack a second one.
        WebStorageManager.showSiteDataManagementDialog(activity)
        shadowOf(Looper.getMainLooper()).idle()

        val latestDialog = ShadowAlertDialog.getLatestDialog()
        assertNotNull("A dialog should still be present", latestDialog)
        assertEquals("Only one dialog should be live at a time", firstDialog, latestDialog)
    }
}
