package app.pdmonitor.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.staticCompositionLocalOf
import app.pdmonitor.core.Field

val LocalArabic = staticCompositionLocalOf { false }

/** One text of the app in both languages. The Arabic still needs a native speaker's check. */
class Words(private val en: String, private val ar: String) {
    fun get(arabic: Boolean) = if (arabic) ar else en

    /** The text in the language on screen, with `{}` replaced by [with] in order. */
    @Composable
    operator fun invoke(vararg with: Any): String = fill(LocalArabic.current, *with)

    fun fill(arabic: Boolean, vararg with: Any) = with.fold(get(arabic)) { text, part -> text.replaceFirst("{}", part.toString()) }
}

@Composable
fun Field.words() = label(LocalArabic.current)

object T {
    val appName = Words("PD Monitor", "PD Monitor")
    val otherLanguage = Words("العربية", "English")
    val back = Words("Back", "رجوع")
    val close = Words("Close", "إغلاق")
    val cancel = Words("Cancel", "إلغاء")
    val save = Words("Save", "حفظ")
    val saved = Words("Saved.", "تم الحفظ.")
    val tryAgain = Words("Try again", "حاول مرة أخرى")
    val loading = Words("Loading", "جارٍ التحميل")
    val noConnection = Words("There is no connection to PD Monitor. Check your internet and try again.", "لا يوجد اتصال بـ PD Monitor. تحقق من الإنترنت وحاول مرة أخرى.")
    val failed = Words("That did not work. Try again.", "لم ينجح ذلك. حاول مرة أخرى.")
    val trial = Words("Test version. Use made-up readings only.", "نسخة تجريبية. استخدم قراءات وهمية فقط.")
    val notWatched = Words("Nobody watches this in real time. If you feel unwell, call your clinic.", "لا أحد يراقب هذا في الوقت الفعلي. إذا شعرت بتوعك فاتصل بعيادتك.")

    // Signing in
    val signIn = Words("Sign in", "تسجيل الدخول")
    val signInAgain = Words("Please sign in again. Readings that were not sent yet are still on this phone.", "يرجى تسجيل الدخول مرة أخرى. القراءات التي لم تُرسل بعد ما زالت على هذا الهاتف.")
    val contact = Words("Email or mobile number", "البريد الإلكتروني أو رقم الهاتف")
    val password = Words("Password", "كلمة المرور")
    val newPassword = Words("New password", "كلمة مرور جديدة")
    val passwordRule = Words("At least 10 characters", "10 أحرف على الأقل")
    val showPassword = Words("Show password", "إظهار كلمة المرور")
    val forgot = Words("I forgot my password", "نسيت كلمة المرور")
    val sendCode = Words("Send me a code", "أرسل لي رمزًا")
    val newHere = Words("I am new here", "أنا جديد هنا")
    val register = Words("Make an account", "إنشاء حساب")
    val iAm = Words("I am", "أنا")
    val patient = Words("A patient", "مريض")
    val caregiver = Words("A caregiver", "مقدم رعاية")
    val doctorsUseWeb = Words("Doctors use PD Monitor in a web browser.", "يستخدم الأطباء PD Monitor من متصفح الإنترنت.")
    val name = Words("Name", "الاسم")
    val birthDate = Words("Birth date (day/month/year)", "تاريخ الميلاد (يوم/شهر/سنة)")
    val treatment = Words("Treatment", "العلاج")
    val treatmentCapd = Words("By hand during the day (CAPD)", "يدوي خلال النهار (CAPD)")
    val treatmentApd = Words("With a machine at night (APD)", "بالجهاز ليلًا (APD)")
    val cycler = Words("Machine model, if you know it", "طراز الجهاز، إن كنت تعرفه")
    val outside = Words("Also send me reminders outside the app. They never contain health information.", "أرسل لي تذكيرات خارج التطبيق أيضًا. لا تحتوي أبدًا على معلومات صحية.")
    val codeSent = Words("We sent a code to {}. It works for 15 minutes.", "أرسلنا رمزًا إلى {}. يعمل لمدة 15 دقيقة.")
    val code = Words("Code", "الرمز")
    val confirm = Words("Confirm", "تأكيد")
    val resend = Words("Send a new code", "إرسال رمز جديد")
    val otp = Words("Code from your authenticator app", "الرمز من تطبيق المصادقة")
    val passwordChanged = Words("Your password was changed. Sign in with the new one.", "تم تغيير كلمة المرور. سجل الدخول بالكلمة الجديدة.")
    val server = Words("Server address", "عنوان الخادم")
    val badServer = Words("This is not a web address.", "هذا ليس عنوان موقع صحيحًا.")

    // Home
    val home = Words("Home", "الرئيسية")
    val history = Words("Readings", "القراءات")
    val people = Words("My team", "فريقي")
    val settings = Words("Settings", "الإعدادات")
    val messages = Words("Messages", "الرسائل")
    val newMessages = Words("Messages, {} new", "الرسائل، {} جديدة")
    val waitingForYou = Words("Waiting for you", "بانتظارك")
    val sendNew = Words("Send new readings", "إرسال قراءات جديدة")
    val forWhom = Words("For whom?", "لمن؟")
    val capd = Words("CAPD day", "يوم غسيل يدوي (CAPD)")
    val apd = Words("APD treatment", "غسيل آلي (APD)")
    val measurement = Words("Blood pressure, weight, temperature", "ضغط الدم والوزن والحرارة")
    val capdHint = Words("Your exchanges of one day", "تبديلاتك ليوم واحد")
    val apdHint = Words("One night with the machine", "ليلة واحدة مع الجهاز")
    val measurementHint = Words("From your home devices", "من أجهزتك المنزلية")
    val asksAccess = Words("{} asks to see your readings", "{} يطلب رؤية قراءاتك")
    val noPatients = Words("You are not helping any patient yet. Ask the patient to make a code for you in their app, then enter it here.", "أنت لا تساعد أي مريض بعد. اطلب من المريض إنشاء رمز لك في تطبيقه ثم أدخله هنا.")
    val recent = Words("Last readings", "آخر القراءات")
    val none = Words("Nothing yet.", "لا شيء بعد.")
    val more = Words("Show more", "عرض المزيد")

    // Sending
    val takePhoto = Words("Take a photo", "التقط صورة")
    val anotherPhoto = Words("Take another photo", "التقط صورة أخرى")
    val choosePhoto = Words("Choose from my photos", "اختر من صوري")
    val typeIn = Words("Type the values", "اكتب القيم")
    val howPhoto = Words("Hold the phone straight above. Use good light, avoid glare, and get every number in the picture.", "أمسك الهاتف مستقيمًا فوقها. استخدم إضاءة جيدة وتجنب الانعكاس وأدخل كل الأرقام في الصورة.")
    val whatIsIt = Words("What does the photo show?", "ماذا تُظهر الصورة؟")
    val photoFailed = Words("This photo could not be used. Try another one.", "تعذر استخدام هذه الصورة. جرّب صورة أخرى.")
    val noCamera = Words("PD Monitor may not use the camera. You can allow it in the phone's settings.", "لا يُسمح لـ PD Monitor باستخدام الكاميرا. يمكنك السماح بذلك في إعدادات الهاتف.")
    val exchangeNumber = Words("Belongs to exchange", "تخص التبديل")
    val bagNumber = Words("Bag", "الكيس")
    val less = Words("One less", "أقل بواحد")
    val plus = Words("One more", "أكثر بواحد")
    val remove = Words("Remove", "حذف")
    val photo = Words("Photo", "صورة")
    val comment = Words("Comment for your doctor (optional)", "تعليق لطبيبك (اختياري)")
    val sendPhotos = Words("Send photos", "إرسال الصور")
    val sending = Words("Sending", "جارٍ الإرسال")
    val sentTitle = Words("Your readings were sent", "تم إرسال قراءاتك")
    val sentText = Words("The doctors who have access can see them now. There is nothing else to do.", "يستطيع الأطباء المسموح لهم رؤيتها الآن. لا يوجد شيء آخر لفعله.")
    val laterTitle = Words("Saved on this phone", "محفوظة على هذا الهاتف")
    val laterText = Words("There is no connection now. PD Monitor sends your readings when there is one.", "لا يوجد اتصال الآن. سيرسل PD Monitor قراءاتك عند توفره.")
    val patientConfirms = Words("The patient has to confirm", "على المريض أن يؤكد")
    val patientConfirmsText = Words("The values are saved. The patient confirms them in their own app, and then the doctors see them.", "تم حفظ القيم. يؤكدها المريض في تطبيقه ثم يراها الأطباء.")
    val refusedTitle = Words("Not sent", "لم تُرسل")
    val done = Words("Done", "تم")
    val change = Words("Change", "تعديل")
    val throwAway = Words("Throw away", "تجاهل")
    val throwAwayAsk = Words("Throw these readings away? This cannot be undone.", "هل تريد تجاهل هذه القراءات؟ لا يمكن التراجع عن ذلك.")
    val stateDraft = Words("Not finished", "غير مكتمل")
    val stateWaiting = Words("Waiting for a connection", "بانتظار الاتصال")
    val stateRefused = Words("Not sent. Open to see why.", "لم تُرسل. افتح لمعرفة السبب.")

    // Checking values
    val readingPhoto = Words("Reading your photos", "تجري قراءة صورك")
    val readingText = Words("This takes a few seconds. You can close this page and come back later.", "يستغرق ذلك بضع ثوانٍ. يمكنك إغلاق هذه الصفحة والعودة لاحقًا.")
    val check = Words("Check the values", "تحقق من القيم")
    val checkHint = Words("Compare every value with your photo. Marked values need your attention.", "قارن كل قيمة بصورتك. القيم المميزة تحتاج إلى انتباهك.")
    val typeHint = Words("Leave a box empty if you do not have that value.", "اترك الخانة فارغة إذا لم تكن لديك القيمة.")
    val notRead = Words("The photo could not be read. Please type the values.", "تعذرت قراءة الصورة. يرجى كتابة القيم.")
    val exchange = Words("Exchange {}", "التبديل {}")
    val cycle = Words("Cycle {}", "الدورة {}")
    val bag = Words("Bag {}", "الكيس {}")
    val addExchange = Words("Add an exchange", "إضافة تبديل")
    val addCycle = Words("Add a cycle", "إضافة دورة")
    val addBag = Words("Add a bag", "إضافة كيس")
    val moreBoxes = Words("More boxes", "خانات أخرى")
    val fewerBoxes = Words("Fewer boxes", "خانات أقل")
    val today = Words("Today", "اليوم")
    val yesterday = Words("Yesterday", "أمس")
    val dateFormat = Words("day/month/year", "يوم/شهر/سنة")
    val timeFormat = Words("Such as 07:30", "مثل 07:30")
    val durationFormat = Words("Hours:minutes, such as 9:05", "ساعات:دقائق، مثل 9:05")
    val minus = Words("Change plus or minus", "تغيير موجب أو سالب")
    val notChosen = Words("Not chosen", "لم يتم الاختيار")
    val right = Words("This is right", "هذه صحيحة")
    val unknown = Words("I do not know", "لا أعرف")
    val confirmSend = Words("These values are right. Send.", "هذه القيم صحيحة. أرسل.")
    val confirmHint = Words("Sending confirms the values.", "الإرسال يؤكد القيم.")
    val someMissing = Words("Some values still need your attention. They are marked.", "ما زالت بعض القيم تحتاج إلى انتباهك. وهي مميزة.")
    val lookAgain = Words("Please look once more", "يرجى النظر مرة أخرى")
    val goBack = Words("Let me correct them", "دعني أصححها")
    val sendAsTheyAre = Words("Send as they are", "أرسلها كما هي")
    val notSaved = Words("Your changes could not be saved. Leave this page anyway?", "تعذر حفظ تغييراتك. هل تريد مغادرة الصفحة على أي حال؟")
    val leaveCorrections = Words("Your corrections were not sent. Leave this page anyway?", "لم تُرسل تصحيحاتك. هل تريد مغادرة الصفحة على أي حال؟")
    val stay = Words("Stay", "البقاء")
    val leave = Words("Leave", "مغادرة")

    private val problems = mapOf(
        "REQUIRED" to Words("This is needed", "هذه مطلوبة"),
        "FUTURE" to Words("This date is in the future", "هذا التاريخ في المستقبل"),
        "NO_READING" to Words("Enter at least one reading", "أدخل قراءة واحدة على الأقل"),
        "UNSURE" to Words("Hard to read. Is this right?", "صعبة القراءة. هل هي صحيحة؟"),
        "UNREADABLE" to Words("Not readable. Please type it.", "غير مقروءة. يرجى كتابتها."),
        "PHOTOS_DISAGREE" to Words("Two photos show different values", "الصورتان تعرضان قيمتين مختلفتين"),
        "DATE" to Words("This is not a date", "هذا ليس تاريخًا صحيحًا"),
        "TIME" to Words("Use a 24-hour time, such as 19:30", "استخدم نظام 24 ساعة، مثل 19:30"),
        "DURATION" to Words("Use hours and minutes, such as 1:30", "استخدم الساعات والدقائق، مثل 1:30"),
        "NUMBER" to Words("This is not a number", "هذا ليس رقمًا"),
        "WHOLE_NUMBER" to Words("Use a whole number", "استخدم رقمًا صحيحًا"),
        "NEGATIVE" to Words("This cannot be below zero", "لا يمكن أن تكون أقل من الصفر"),
        "TOO_LONG" to Words("This is too long", "هذا طويل جدًا"),
    )
    fun problem(name: String) = problems.getValue(name)

    private val warnings = mapOf(
        "out_of_range" to Words("{} is unusual", "{}: قيمة غير معتادة"),
        "uf_mismatch" to Words("{}: drain minus fill is {}, but {} was written", "{}: التصريف ناقص التعبئة يساوي {} لكن المكتوب {}"),
        "half_blood_pressure" to Words("Only one of the two blood pressure values is filled in", "إحدى قيمتي ضغط الدم فقط مكتوبة"),
        "same_day_already_sent" to Words("You already sent readings for this day", "أرسلت قراءات لهذا اليوم من قبل"),
        "photo_already_sent" to Words("You already sent this photo", "أرسلت هذه الصورة من قبل"),
    )
    fun warning(code: String) = warnings[code] ?: Words("Please check the values", "يرجى التحقق من القيم")

    private val categories = mapOf(
        "apd_machine" to Words("Dialysis machine", "جهاز الغسيل"),
        "capd_log" to Words("CAPD log sheet", "سجل الغسيل اليدوي"),
        "bag_label" to Words("Solution bag label", "ملصق كيس المحلول"),
        "blood_pressure" to Words("Blood pressure device", "جهاز ضغط الدم"),
        "weight" to Words("Scale", "الميزان"),
        "temperature" to Words("Thermometer", "ميزان الحرارة"),
        "other" to Words("Something else (it is not read)", "شيء آخر (لا تتم قراءته)"),
    )
    fun category(name: String) = categories[name] ?: photo

    fun kind(name: String) = when (name) { "capd" -> capd; "apd" -> apd; else -> measurement }
    fun kindHint(name: String) = when (name) { "capd" -> capdHint; "apd" -> apdHint; else -> measurementHint }
    fun part(name: String) = when (name) { "cycle" -> cycle; "exchange" -> exchange; else -> bag }
    fun addPart(name: String) = when (name) { "cycle" -> addCycle; "exchange" -> addExchange; else -> addBag }

    private val statuses = mapOf(
        "pending" to Words("Not finished", "غير مكتمل"),
        "processing" to Words("Being read", "تجري قراءته"),
        "awaiting_confirmation" to Words("Check and send", "تحقق وأرسل"),
        "submitted" to Words("Sent", "أُرسل"),
        "clarification" to Words("Question from your doctor", "سؤال من طبيبك"),
        "reviewed" to Words("Reviewed by your doctor", "راجعه طبيبك"),
    )
    fun status(name: String) = statuses[name] ?: Words(name, name)

    // One submission
    val question = Words("Your doctor asks", "يسأل طبيبك")
    val yourAnswer = Words("Your answer", "إجابتك")
    val sendAnswer = Words("Send answer", "إرسال الإجابة")
    val correctFirst = Words("Correct the values", "تصحيح القيم")
    val correctedHint = Words("Corrected values are sent now. After that, answer the question.", "تُرسل القيم المصححة الآن. بعد ذلك أجب عن السؤال.")
    val sentBy = Words("Sent by {}", "أرسلها {}")
    val yourComment = Words("Comment", "تعليق")
    val corrected = Words("Corrected. It was {}.", "تم التصحيح. كانت {}.")
    val fluidRemoved = Words("Fluid removed", "السائل المُزال")
    val fluidKept = Words("Fluid kept", "السائل المتبقي")
    val unknownValue = Words("Not known", "غير معروف")

    // People
    val whoSees = Words("Who can see my readings", "من يمكنه رؤية قراءاتي")
    val whoSeesText = Words("Only people you allow. You can stop this at any time.", "فقط من تسمح لهم. يمكنك إيقاف ذلك في أي وقت.")
    val nobody = Words("Nobody can see your readings yet.", "لا أحد يستطيع رؤية قراءاتك بعد.")
    val inviteDoctor = Words("Add a doctor", "إضافة طبيب")
    val inviteCaregiver = Words("Add a caregiver", "إضافة مقدم رعاية")
    val doctor = Words("Doctor", "طبيب")
    val caregiverRole = Words("Caregiver", "مقدم رعاية")
    val verified = Words("Registration checked", "تم التحقق من ترخيصه")
    val notVerified = Words("Registration not checked", "لم يتم التحقق من ترخيصه")
    val codeTitle = Words("Give this code to them", "أعطهم هذا الرمز")
    val codeText = Words("It works once, until {}. They ask for access with it, and then you decide.", "يعمل مرة واحدة حتى {}. يطلبون به الوصول ثم تقرر أنت.")
    val codesOpen = Words("Codes not used yet", "رموز لم تُستخدم بعد")
    val codeUntil = Words("{}, until {}", "{}، حتى {}")
    val cancelCode = Words("Cancel code", "إلغاء الرمز")
    val doctorSees = Words("If you allow this, the doctor sees all your readings, photos and comments, and can write notes.", "إذا سمحت بذلك فسيرى الطبيب كل قراءاتك وصورك وتعليقاتك ويمكنه كتابة ملاحظات.")
    val caregiverSees = Words("If you allow this, the caregiver can send readings for you, and sees only what they sent.", "إذا سمحت بذلك فيمكن لمقدم الرعاية إرسال قراءات نيابة عنك، ويرى فقط ما أرسله.")
    val mayConfirm = Words("They may also confirm the values for me", "يمكنه أيضًا تأكيد القيم نيابة عني")
    val confirmsYes = Words("Confirms values for you", "يؤكد القيم نيابة عنك")
    val confirmsNo = Words("You confirm the values yourself", "أنت تؤكد القيم بنفسك")
    val allow = Words("Allow", "سماح")
    val refuse = Words("Refuse", "رفض")
    val stopAccess = Words("Stop access", "إيقاف الوصول")
    val stopAsk = Words("{} will no longer see your readings. They need a new code to ask again.", "لن يرى {} قراءاتك بعد الآن. سيحتاج إلى رمز جديد ليطلب مرة أخرى.")
    val stopHelping = Words("Stop helping", "إيقاف المساعدة")
    val stopHelpingAsk = Words("You will no longer be able to send readings for {}.", "لن تتمكن بعد الآن من إرسال قراءات لـ {}.")
    val past = Words("Earlier", "سابقًا")
    val helping = Words("People I help", "من أساعدهم")
    val enterCode = Words("Enter a patient's code", "أدخل رمز المريض")
    val askAccess = Words("Ask to help", "اطلب المساعدة")
    val waitingPatient = Words("Waiting for the patient to answer", "بانتظار رد المريض")
    val notesTitle = Words("Plan and notes from my doctor", "الخطة والملاحظات من طبيبي")
    val planTitle = Words("Treatment plan", "خطة العلاج")
    val planFrom = Words("From {}, by {}", "من {}، بواسطة {}")
    val notes = Words("Notes", "الملاحظات")
    private val access = mapOf(
        "requested" to Words("Asked", "طلب"), "approved" to Words("Allowed", "سُمح"), "declined" to Words("Refused", "رُفض"),
        "revoked" to Words("Ended", "انتهى"), "expired" to Words("Expired", "انتهت المهلة"),
        "active" to Words("Has access", "لديه وصول"), "pending" to Words("Asks for access", "يطلب الوصول"),
    )
    fun access(name: String) = access[name] ?: Words(name, name)

    // Settings
    val myDetails = Words("My details", "بياناتي")
    val detailsHint = Words("Your doctors can see earlier details too.", "يمكن لأطبائك رؤية البيانات السابقة أيضًا.")
    val language = Words("Language", "اللغة")
    val changePassword = Words("Change password", "تغيير كلمة المرور")
    val oldPassword = Words("Current password", "كلمة المرور الحالية")
    val changePasswordHint = Words("You then sign in again on every phone.", "بعد ذلك تسجل الدخول مرة أخرى على كل هاتف.")
    val signOut = Words("Sign out", "تسجيل الخروج")
    val signOutAsk = Words("Not sent yet, only on this phone: {}. Signing out deletes them.", "لم تُرسل بعد وموجودة على هذا الهاتف فقط: {}. تسجيل الخروج يحذفها.")
    val everywhere = Words("Sign out on every phone", "تسجيل الخروج من كل الهواتف")
    val closeAccount = Words("Close my account", "إغلاق حسابي")
    val closeAccountText = Words("Everyone loses access and you can no longer sign in. Health records are kept for as long as the law requires.", "يفقد الجميع الوصول ولن تتمكن من تسجيل الدخول. تُحفظ السجلات الصحية للمدة التي يفرضها القانون.")
    val version = Words("Version {}", "الإصدار {}")

    private val monthsEn = listOf("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    private val monthsAr = listOf("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر")
    fun month(index: Int, arabic: Boolean) = (if (arabic) monthsAr else monthsEn)[index]
}
