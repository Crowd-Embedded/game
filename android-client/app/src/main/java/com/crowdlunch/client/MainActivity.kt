package com.crowdlunch.client

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.crowdlunch.client.ui.PlayerApp
import com.crowdlunch.client.ui.theme.CrowdLunchTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        setContent {
            CrowdLunchTheme {
                PlayerApp()
            }
        }
    }
}
