package com.microai.musicstudio.os

import android.content.Context
import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.Room
import androidx.room.RoomDatabase

@Entity(tableName = "track_history")
data class TrackEntity(
    @PrimaryKey(autoGenerate = true) val id: Long = 0L,
    val midiPath: String,
    val mood: String,
    val keyName: String,
    val bpm: Int,
    val instrument: String,
    val groove: String,
    val score: Float,
    val notes: Int,
    val durationSec: Float,
    val engineMode: String,
    val profile: String,
    val createdAtMs: Long = System.currentTimeMillis(),
)

@Dao
interface TrackDao {
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insert(track: TrackEntity): Long

    @Query("SELECT * FROM track_history ORDER BY createdAtMs DESC LIMIT :limit")
    suspend fun latest(limit: Int = 50): List<TrackEntity>

    @Query("SELECT * FROM track_history WHERE profile = :profile ORDER BY score DESC LIMIT :limit")
    suspend fun bestForProfile(profile: String, limit: Int = 20): List<TrackEntity>

    @Query("DELETE FROM track_history WHERE id = :id")
    suspend fun deleteById(id: Long)
}

@Database(entities = [TrackEntity::class], version = 1, exportSchema = false)
abstract class StudioDatabase : RoomDatabase() {
    abstract fun trackDao(): TrackDao

    companion object {
        @Volatile
        private var instance: StudioDatabase? = null

        fun get(context: Context): StudioDatabase {
            return instance ?: synchronized(this) {
                instance ?: Room.databaseBuilder(
                    context.applicationContext,
                    StudioDatabase::class.java,
                    "microai_studio.db",
                ).fallbackToDestructiveMigration().build().also { instance = it }
            }
        }
    }
}
