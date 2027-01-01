plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("org.jetbrains.kotlin.kapt")
    id("com.chaquo.python")
}

android {
    namespace = "com.microai.musicstudio"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.microai.musicstudio"
        minSdk = 24
        targetSdk = 34
        versionCode = 23
        versionName = "23.0.0"

        ndk {
            abiFilters += listOf("arm64-v8a", "armeabi-v7a")
        }

        externalNativeBuild {
            cmake {
                cppFlags += "-std=c++17"
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }

    buildFeatures {
        compose = true
    }

    externalNativeBuild {
        cmake {
            path = file("src/main/cpp/CMakeLists.txt")
            version = "3.22.1"
        }
    }

    packaging {
        resources {
            excludes += "/META-INF/{AL2.0,LGPL2.1}"
        }
    }
}

chaquopy {
    defaultConfig {
        version = "3.11"
        // Core music_engine v22.0 runs pure Python (no torch/numpy/mido required).
        // Add pip packages below only if needed on device.
    }
}

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2024.09.00")
    implementation(composeBom)
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.activity:activity-compose:1.9.2")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.5")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.5")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.material3:material3")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")

    // OS-level features: WorkManager (charging background jobs) + Room SQLite native
    implementation("androidx.work:work-runtime-ktx:2.9.1")
    implementation("androidx.room:room-runtime:2.6.1")
    implementation("androidx.room:room-ktx:2.6.1")
    kapt("androidx.room:room-compiler:2.6.1")

    // PyTorch Mobile Lite (.ptl ~55MB native lib) ĐÃ GỠ theo GĐ3+4:
    // model thật chuyển sang ONNX Runtime và KHÔNG nhúng APK — người dùng tải
    // music_int8_balanced.onnx vào music_model/ qua Trạm tài nguyên 📦 trong app.
    // PtlModelBridge vẫn giữ (nạp bằng reflection) cho máy tự chép file .ptl cũ.

    // ONNX Runtime Android — suy luận music_int8_balanced.onnx (vocab 8256, 16L, dim1152)
    implementation("com.microsoft.onnxruntime:onnxruntime-android:1.17.0")

    // Trạm tài nguyên: tải model/soundfont + truy cập SAF music_model/
    // (AssetDownloadManager dùng HttpURLConnection có sẵn để APK nhẹ ~20MB;
    //  có thể thêm com.squareup.okhttp3:okhttp:4.12.0 nếu cần resume download)
    implementation("androidx.documentfile:documentfile:1.0.1")
}
