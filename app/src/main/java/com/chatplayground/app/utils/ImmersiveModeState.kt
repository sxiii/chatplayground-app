package com.chatplayground.app.utils

import android.content.SharedPreferences

/** Pure state and persistence rules for the immersive-mode setting. */
object ImmersiveModeState {
    private const val KEY_IMMERSIVE_MODE = PreferenceKeys.Keys.IMMERSIVE_MODE

    var isImmersive: Boolean = false
        private set

    /** Seam decoupling state application from the Android window API. */
    fun interface WindowApplier {
        fun apply(immersive: Boolean)
    }

    fun load(preferences: SharedPreferences) {
        isImmersive = preferences.getBoolean(KEY_IMMERSIVE_MODE, false)
    }

    fun toggle(preferences: SharedPreferences? = null): Boolean {
        isImmersive = !isImmersive
        preferences?.edit()?.putBoolean(KEY_IMMERSIVE_MODE, isImmersive)?.apply()
        return isImmersive
    }

    fun applyTo(applier: WindowApplier) {
        applier.apply(isImmersive)
    }

    fun resetForTesting() {
        isImmersive = false
    }
}
