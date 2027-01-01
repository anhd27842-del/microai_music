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
 * TopBar mảnh 44dp với logo tự vẽ, chấm trạng thái engine, nhãn Offline,
 * và 3 nút mở bảng Mix / DNA / Cài đặt & Hướng dẫn.
 */
@Composable
fun StudioTopBar(
    ptlActive: Boolean,
    privacyMode: Boolean,
    onOpenMix: () -> Unit,
    onOpenDna: () -> Unit,
    onOpenStudioTools: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val badgeColor by animateColorAsState(
        targetValue = if (ptlActive) StudioColors.Success else StudioColors.Secondary,
        label = "engineBadgeColor",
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
                Box(
                    modifier = Modifier
                        .size(6.dp)
                        .clip(CircleShape)
                        .background(badgeColor)
                )
                if (privacyMode) {
                    Spacer(Modifier.width(6.dp))
                    Box(
                        modifier = Modifier
                            .clip(RoundedCornerShape(8.dp))
                            .background(StudioColors.Success.copy(alpha = 0.14f))
                            .padding(horizontal = 5.dp, vertical = 2.dp),
                    ) {
                        Text(
                            text = "OFFLINE",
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

/**
 * Thanh chọn nguồn sinh nhạc rõ ràng giữa:
 *  - AI Model (.ptl)  → Bắt buộc chạy bằng model thần kinh .ptl, không tự fallback Python.
 *  - Python thuần     → Chạy bộ phối khí thuật toán offline nhanh, ổn định.
 */
@Composable
fun EngineModeSelector(
    usePtlModel: Boolean,
    ptlAssetAvailable: Boolean,
    onSelectMode: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
) {
    val shape = RoundedCornerShape(14.dp)
    Row(
        modifier = modifier
            .fillMaxWidth()
            .clip(shape)
            .background(StudioColors.Surface)
            .border(1.dp, StudioColors.Border.copy(alpha = 0.7f), shape)
            .padding(3.dp),
        horizontalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        EngineTab(
            label = if (ptlAssetAvailable) "AI Model (.ptl)" else "AI Model (chưa có file)",
            selected = usePtlModel,
            accent = StudioColors.Primary,
            modifier = Modifier.weight(1f),
            onClick = { onSelectMode(true) },
        )
        EngineTab(
            label = "Python thuần",
            selected = !usePtlModel,
            accent = StudioColors.Secondary,
            modifier = Modifier.weight(1f),
            onClick = { onSelectMode(false) },
        )
    }
}

@Composable
private fun EngineTab(
    label: String,
    selected: Boolean,
    accent: androidx.compose.ui.graphics.Color,
    modifier: Modifier = Modifier,
    onClick: () -> Unit,
) {
    val shape = RoundedCornerShape(11.dp)
    Box(
        modifier = modifier
            .height(30.dp)
            .clip(shape)
            .background(if (selected) accent.copy(alpha = 0.22f) else androidx.compose.ui.graphics.Color.Transparent)
            .border(
                width = if (selected) 1.dp else 0.dp,
                color = if (selected) accent.copy(alpha = 0.8f) else androidx.compose.ui.graphics.Color.Transparent,
                shape = shape,
            )
            .clickable(onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = label,
            color = if (selected) StudioColors.TextPrimary else StudioColors.TextMuted,
            fontSize = 11.sp,
            fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Normal,
        )
    }
}
