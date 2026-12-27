package app.pdmonitor.core

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class User(
    val id: Long,
    val role: String,
    val name: String,
    val contact: String,
    val language: String = "en",
    @SerialName("outside_messages") val outsideMessages: Boolean = false,
    @SerialName("mfa_enabled") val twoStep: Boolean = false,
) {
    val isPatient get() = role == "patient"
    val isDoctor get() = role == "doctor"
}

@Serializable
data class Tokens(val access: String, val refresh: String)

@Serializable
internal data class SignedIn(val access: String, val refresh: String, val user: User)

@Serializable
data class PatientProfile(
    val id: Long,
    val name: String,
    @SerialName("birth_date") val birthDate: String,
    @SerialName("treatment_type") val treatmentType: String,
    @SerialName("cycler_model") val cyclerModel: String = "",
    /** Earlier details, only when a doctor opens the patient. */
    val changes: List<ProfileChange> = emptyList(),
)

@Serializable
data class ProfileChange(val field: String, val old: String = "", val new: String = "", val at: String)

@Serializable
data class DoctorDetails(
    @SerialName("legal_name") val legalName: String,
    @SerialName("registration_number") val registrationNumber: String,
    val specialty: String,
    val organizations: List<String>,
)

@Serializable
data class DoctorProfile(
    @SerialName("legal_name") val legalName: String,
    @SerialName("registration_number") val registrationNumber: String,
    val specialty: String,
    val organizations: List<String>,
    val verification: String,
    @SerialName("license_expires_on") val licenseExpiresOn: String? = null,
    @SerialName("changed_since_verified") val changedSinceVerified: Boolean = false,
    val documents: List<DoctorDocument> = emptyList(),
    val decisions: List<Decision> = emptyList(),
)

@Serializable
data class DoctorDocument(val id: Long, val kind: String, @SerialName("uploaded_at") val uploadedAt: String)

@Serializable
data class Decision(val decision: String, val reason: String = "", val at: String)

@Serializable
data class Registration(
    val role: String,
    val contact: String,
    val password: String,
    val name: String,
    val language: String,
    @SerialName("outside_messages") val outsideMessages: Boolean = false,
    val patient: PatientDetails? = null,
    val doctor: DoctorDetails? = null,
)

@Serializable
data class PatientDetails(
    @SerialName("birth_date") val birthDate: String,
    @SerialName("treatment_type") val treatmentType: String,
    @SerialName("cycler_model") val cyclerModel: String = "",
)

/** One field of the forms. The server decides which exist, so clinicians can change them without a new app. */
@Serializable
data class Field(
    val key: String,
    val kind: String,
    val part: String,
    val type: String,
    @SerialName("label_en") val labelEn: String,
    @SerialName("label_ar") val labelAr: String,
    val unit: String = "",
    val choices: List<List<String>> = emptyList(),
    val required: Boolean = false,
) {
    fun label(arabic: Boolean) = if (arabic) labelAr else labelEn

    /** The words for a stored choice, or null when the value is not one of the choices. */
    fun choiceLabel(value: String, arabic: Boolean) =
        choices.firstOrNull { it.first() == value }?.getOrNull(if (arabic) 2 else 1)
}

@Serializable
data class Person(val name: String, val role: String)

@Serializable
data class Page<T>(val count: Int, val next: String? = null, val results: List<T>)

@Serializable
data class SubmissionSummary(
    val id: String,
    val patient: Long,
    val kind: String,
    val status: String,
    val date: String? = null,
    @SerialName("uf_ml") val ufMl: Int? = null,
    @SerialName("sent_by") val sentBy: Person? = null,
    @SerialName("created_at") val createdAt: String,
)

@Serializable
data class Submission(
    val id: String,
    val patient: Long,
    val kind: String,
    val status: String,
    val date: String? = null,
    @SerialName("uf_ml") val ufMl: Int? = null,
    @SerialName("sent_by") val sentBy: Person? = null,
    @SerialName("created_at") val createdAt: String,
    @SerialName("confirmed_at") val confirmedAt: String? = null,
    @SerialName("confirmed_by") val confirmedBy: Person? = null,
    @SerialName("reviewed_at") val reviewedAt: String? = null,
    @SerialName("reviewed_by") val reviewedBy: Person? = null,
    val comment: String = "",
    val photos: List<Photo> = emptyList(),
    val observations: List<Observation> = emptyList(),
    val clarifications: List<Clarification> = emptyList(),
) {
    val openQuestion get() = clarifications.firstOrNull { it.answeredAt == null }
}

@Serializable
data class Photo(
    val id: String,
    val category: String,
    val number: Int = 1,
    val reading: String? = null,
    @SerialName("deleted_at") val deletedAt: String? = null,
)

@Serializable
data class Observation(
    val key: String,
    val part: String,
    val number: Int = 0,
    val source: String = "typed",
    val flag: String = "",
    val checked: Boolean = false,
    /** What was read from the photo, before a person checked it. */
    @SerialName("raw_value") val rawValue: String? = null,
    val value: String = "",
    val unit: String = "",
    val status: String = "unconfirmed",
    val photo: String? = null,
    val corrections: List<Correction> = emptyList(),
)

@Serializable
data class Correction(val old: String, val new: String, val by: Person? = null, val at: String)

@Serializable
data class Clarification(
    val question: String,
    val doctor: Person? = null,
    @SerialName("asked_at") val askedAt: String,
    val answer: String = "",
    @SerialName("answered_at") val answeredAt: String? = null,
)

/** A value to save. A null [value] leaves the value as it is, for example when it was only ticked as right. */
@Serializable
data class ValueItem(val key: String, val number: Int = 0, val value: String? = null, val checked: Boolean? = null)

@Serializable
data class Warning(
    val code: String,
    val key: String? = null,
    val number: Int = 0,
    @SerialName("worked_out") val workedOut: Int? = null,
    val written: Int? = null,
)

@Serializable
data class Missing(val key: String, val number: Int = 0, val reason: String)

@Serializable
data class Relationship(
    val id: Long,
    val role: String,
    val status: String,
    @SerialName("may_confirm") val mayConfirm: Boolean = false,
    val patient: Long,
    @SerialName("patient_name") val patientName: String? = null,
    val member: Member,
    @SerialName("requested_at") val requestedAt: String,
    @SerialName("expires_at") val expiresAt: String? = null,
    @SerialName("decided_at") val decidedAt: String? = null,
    val history: List<ConsentEvent> = emptyList(),
)

@Serializable
data class Member(
    val name: String,
    val specialty: String? = null,
    val organization: String = "",
    val verified: Boolean? = null,
)

@Serializable
data class ConsentEvent(val event: String, val at: String)

@Serializable
data class Invitation(
    val id: Long,
    val role: String,
    @SerialName("expires_at") val expiresAt: String,
    val code: String = "",
    /** The code as a QR picture. */
    @SerialName("qr_svg") val qrSvg: String = "",
)

@Serializable
data class Message(
    val id: Long,
    val kind: String,
    val text: String,
    @SerialName("resource_type") val resourceType: String = "",
    @SerialName("resource_id") val resourceId: String = "",
    val at: String,
    @SerialName("read_at") val readAt: String? = null,
)

@Serializable
data class Note(
    val id: Long,
    val submission: String? = null,
    val author: Person? = null,
    @SerialName("shared_with_patient") val shared: Boolean = false,
    /** Newest first. */
    val versions: List<NoteVersion>,
)

@Serializable
data class NoteVersion(val text: String, val at: String)

@Serializable
data class Plan(
    val id: Long,
    @SerialName("treatment_type") val treatmentType: String,
    val text: String,
    @SerialName("starts_on") val startsOn: String,
    val author: Person? = null,
)

/** Confirmed values only, oldest first. */
@Serializable
data class Trends(
    val ultrafiltration: List<DayAmount> = emptyList(),
    @SerialName("blood_pressure") val bloodPressure: List<Pressure> = emptyList(),
    val weight: List<Measure> = emptyList(),
    val temperature: List<Measure> = emptyList(),
)

@Serializable
data class DayAmount(val date: String, val ml: Int)

@Serializable
data class Pressure(val at: String, val systolic: Int, val diastolic: Int)

@Serializable
data class Measure(val at: String, val value: Double)

object Status {
    const val PENDING = "pending"
    const val PROCESSING = "processing"
    const val CHECK = "awaiting_confirmation"
    const val SUBMITTED = "submitted"
    const val QUESTION = "clarification"
    const val REVIEWED = "reviewed"
}

val KINDS = listOf("capd", "apd", "measurement")

/** Kinds of photo that make sense for each kind of reading, the usual one first. */
fun categoriesFor(kind: String): List<String> = when (kind) {
    "apd" -> listOf("apd_machine", "bag_label", "blood_pressure", "weight", "temperature", "other")
    "capd" -> listOf("capd_log", "bag_label", "blood_pressure", "weight", "temperature", "other")
    else -> listOf("blood_pressure", "weight", "temperature", "other")
}

const val MAX_PHOTOS = 12
const val MAX_GROUPS = 12
