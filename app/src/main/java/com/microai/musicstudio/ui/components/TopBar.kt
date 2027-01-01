package com.microai.musicstudio.ui.components

import androidx.compose.animation.animateColorAsState
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.microai.musicstudio.ui.StudioColors

/**
 * Slim 44dp TopBar with code-drawn equalizer logo, AI.ptl status pill,
 * and compact Mix / DNA / Studio Tools icon buttons.
 */
@Composable
fun StudioTopBar(
    ptlActive: Boolean,
    privacyMode: Boolean,
    onTogglePtl: () -> Unit,
    onOpenMix: () -> Unit,
    onOpenDna: () -> Unit,
    onOpenStudioTools: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val badgeColor by animateColorAsState(
        targetValue = if (ptlActive) StudioColors.Success else StudioColors.TextMuted,
        label = "ptlBadgeColor",
    )

    Column(modifier = modifier.fillMaxWidth()) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .height(44.dp)
                .padding(horizontal = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(
                    modifier = Modifier
                        .size(28.dp)
                        .clip(RoundedCornerShape(8.dp))
                        .background(StudioColors.SurfaceElevated)
                        .border(1.dp, StudioColors.Border, RoundedCornerShape(8.dp)),
                    contentAlignment = Alignment.Center,
                ) {
                    StudioLogoIcon(color = StudioColors.Primary, size = 18.dp)
                }
                Spacer(Modifier.width(8.dp))
                Text(
                    text = "STUDIO",
                    color = StudioColors.TextPrimary,
                    fontSize = 15.sp,
                    fontWeight = FontWeight.Bold,
                    letterSpacing = 2.sp,
                )
                Spacer(Modifier.width(8.dp))
                // Compact AI.ptl status toggle pill
                Row(
                    modifier = Modifier
                        .clip(RoundedCornerShape(10.dp))
                        .background(StudioColors.Surface)
                        .border(
                            width = 1.dp,
                            color = if (ptlActive) StudioColors.Primary.copy(alpha = 0.6f) else StudioColors.Border,
                            shape = RoundedCornerShape(10.dp),
                        )
                        .clickable(onClick = onTogglePtl)
                        .padding(horizontal = 7.dp, vertical = 3.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Box(
                        modifier = Modifier
                            .size(6.dp)
                            .clip(CircleShape)
                            .background(badgeColor)
                    )
                    Spacer(Modifier.width(4.dp))
                    Text(
                        text = if (ptlActive) "PTL" else "PY",
                        color = if (ptlActive) StudioColors.TextPrimary else StudioColors.TextSecondary,
                        fontSize = 9.sp,
                        fontWeight = FontWeight.Bold,
                        letterSpacing = 0.6.sp,
                    )
                }
                if (privacyMode) {
                    Spacer(Modifier.width(4.dp))
                    Box(
                        modifier = Modifier
                            .clip(RoundedCornerShape(8.dp))
                            .background(StudioColors.Success.copy(alpha = 0.14f))
                            .padding(horizontal = 5.dp, vertical = 2.dp),
                    ) {
                        Text(
                            text = "OFF",
                            color = StudioColors.Success,
                            fontSize = 8.sp,
                            fontWeight = FontWeight.Bold,
                        )
                    }
                }
            }

            Row(verticalAlignment = Alignment.CenterVertically) {
                IconButton(onClick = onOpenMix, modifier = Modifier.size(34.dp)) {
                    MixerSlidersIcon(color = StudioColors.TextSecondary, size = 18.dp)
                }
                IconButton(onClick = onOpenDna, modifier = Modifier.size(34.dp)) {
                    DnaHelixIcon(color = StudioColors.Secondary, size = 18.dp)
                }
                IconButton(onClick = onOpenStudioTools, modifier = Modifier.size(34.dp)) {
                    LabToolsIcon(color = StudioColors.Primary, size = 18.dp)
                }
            }
        }
        HorizontalDivider(thickness = 1.dp, color = StudioColors.Divider)
    }
}
