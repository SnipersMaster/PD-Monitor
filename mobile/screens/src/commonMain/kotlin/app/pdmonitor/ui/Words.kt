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

    // Administrators, and what only the web page has
    val adminTitle = Words("Administration", "الإدارة")
    val adminsUseWeb = Words("Administrators work on the web page, not in this app. Sign in there with the same account.", "يعمل المديرون من صفحة الويب وليس من هذا التطبيق. سجل الدخول هناك بالحساب نفسه.")
    val openWeb = Words("Open the web page", "فتح صفحة الويب")
    val needsTwoStep = Words("You may need two-step sign-in before you can see patient records. You turn it on once, on the web page.", "قد تحتاج إلى تسجيل الدخول بخطوتين قبل رؤية سجلات المرضى. تفعّله مرة واحدة من صفحة الويب.")

    // Doctors
    val aDoctor = Words("A doctor", "طبيب")
    val doctorRegisters = Words("After you confirm your contact address you send your license. An administrator checks it before you can ask for access to any patient.", "بعد تأكيد عنوان الاتصال ترسل ترخيصك، ويراجعه أحد المديرين قبل أن تتمكن من طلب الوصول إلى أي مريض.")
    val legalName = Words("Full legal name", "الاسم القانوني الكامل")
    val registrationNumber = Words("Professional registration number", "رقم التسجيل المهني")
    val specialty = Words("Specialty", "التخصص")
    val organizations = Words("Hospitals or clinics", "المستشفيات أو العيادات")
    val organizationsHint = Words("One on each line, at most five", "واحدة في كل سطر، خمس على الأكثر")
    val myVerification = Words("My verification", "توثيق حسابي")
    val myVerificationText = Words("License and professional details", "الترخيص والبيانات المهنية")
    val verifyFirst = Words("You can see patients once an administrator has verified you.", "يمكنك رؤية المرضى بعد أن يوثّق أحد المديرين حسابك.")
    val licensePassed = Words("Your license date has passed, so patient records are closed to you. Send your renewed license.", "انتهى تاريخ ترخيصك، ولذلك أُغلقت سجلات المرضى أمامك. أرسل ترخيصك المجدد.")
    val licenseUntil = Words("License valid until {}.", "الترخيص صالح حتى {}.")
    val sendLicense = Words("Send your license to ask for verification.", "أرسل ترخيصك لطلب التوثيق.")
    val beingChecked = Words("An administrator is checking your documents.", "يراجع أحد المديرين وثائقك.")
    val detailsChanged = Words("You changed your details after you were verified. An administrator will check them. Your access goes on until then.", "غيّرت بياناتك بعد توثيق حسابك. سيراجعها أحد المديرين، ويستمر وصولك إلى ذلك الحين.")
    val documents = Words("Documents", "الوثائق")
    val documentKind = Words("Kind of document", "نوع الوثيقة")
    val documentHint = Words("Take a clear photo of it. A PDF file can be sent on the web page.", "التقط صورة واضحة لها. يمكن إرسال ملف PDF من صفحة الويب.")
    val documentSent = Words("Your document is sent.", "تم إرسال وثيقتك.")
    val photographDocument = Words("Photograph the document", "تصوير الوثيقة")
    val professionalDetails = Words("Professional details", "البيانات المهنية")
    val closeAccountDoctor = Words("This ends your access to every patient and cannot be undone. Reviews and notes you wrote stay in the patients' records.", "ينهي هذا وصولك إلى جميع المرضى ولا يمكن التراجع عنه. تبقى مراجعاتك وملاحظاتك في سجلات المرضى.")
    private val verifications = mapOf(
        "incomplete" to Words("Documents missing", "الوثائق ناقصة"), "pending" to Words("Waiting for an administrator", "بانتظار أحد المديرين"),
        "more_info" to Words("More information needed", "مطلوب معلومات إضافية"), "verified" to Words("Verified", "موثّق"),
        "rejected" to Words("Rejected", "مرفوض"),
    )
    fun verification(name: String) = verifications[name] ?: Words(name, name)
    private val documentKinds = mapOf(
        "license" to Words("License", "الترخيص"), "specialty" to Words("Specialty certificate", "شهادة التخصص"),
        "identity" to Words("Identity document", "وثيقة الهوية"), "other" to Words("Other document", "وثيقة أخرى"),
    )
    fun document(kind: String) = documentKinds[kind] ?: documentKinds.getValue("other")

    val toReview = Words("To review", "للمراجعة")
    val toReviewCount = Words("To review ({})", "للمراجعة ({})")
    val nothingToReview = Words("Nothing is waiting for you.", "لا يوجد شيء بانتظارك.")
    val moreToReview = Words("And {} more. Open the patient to see all.", "و{} أخرى. افتح صفحة المريض لرؤية الكل.")
    val questionsOpen = Words("Waiting for the patient's answer", "بانتظار إجابة المريض")
    val notWatchedDoctor = Words("PD Monitor does not raise clinical alarms. The order does not show how urgent a patient is.", "لا يطلق PD Monitor إنذارات سريرية. لا يدل الترتيب على مدى استعجال حالة المريض.")
    private val doctorStatuses = mapOf(
        "submitted" to toReview, "clarification" to Words("Question sent", "أُرسل سؤال"), "reviewed" to Words("Reviewed", "تمت المراجعة"),
    )
    private val unconfirmed = Words("Not confirmed by the patient", "لم يؤكدها المريض")
    fun doctorStatus(name: String) = doctorStatuses[name] ?: unconfirmed
    fun treatmentShort(name: String) = when (name) { "capd" -> shortCapd; "apd" -> shortApd; else -> Words(name, name) }
    fun kindShort(name: String) = if (name == "measurement") measurement else treatmentShort(name)
    private val shortCapd = Words("CAPD", "CAPD")
    private val shortApd = Words("APD", "APD")

    val myPatients = Words("My patients", "مرضاي")
    val searchPatients = Words("Search my patients", "البحث في مرضاي")
    val search = Words("Search", "بحث")
    val noSuchPatient = Words("None of your patients has this name.", "لا أحد من مرضاك بهذا الاسم.")
    val noPatientsYet = Words("No patient has given you access yet. Ask a patient for a code from their app.", "لم يمنحك أي مريض الوصول بعد. اطلب من المريض رمزًا من تطبيقه.")
    val askForAccess = Words("Ask for access", "طلب الوصول")
    val askForAccessHint = Words("The patient makes a code in the app and gives it to you. It works once, for three days.", "ينشئ المريض رمزًا في التطبيق ويعطيك إياه. يعمل الرمز مرة واحدة خلال ثلاثة أيام.")
    val codeFromPatient = Words("Code from the patient", "الرمز من المريض")
    val onBehalfOf = Words("You ask on behalf of", "تطلب نيابة عن")
    val patientAsked = Words("The patient has been asked. You see the record once they approve.", "تم إرسال الطلب إلى المريض. سترى السجل عندما يوافق.")
    val waitingForPatient = Words("Waiting for the patient", "بانتظار المريض")
    val askedOn = Words("Asked on {}, open until {}", "طُلب في {}، ومفتوح حتى {}")
    val withdraw = Words("Withdraw", "سحب الطلب")

    val age = Words("Age", "العمر")
    val born = Words("Birth date", "تاريخ الميلاد")
    val cyclerModel = Words("APD machine model", "طراز جهاز الغسيل الآلي")
    val accessSince = Words("Access since", "الوصول منذ")
    val allReadings = Words("All readings", "كل القراءات")
    val all = Words("All", "الكل")
    val profileChanges = Words("Changes to the profile", "تغييرات الملف الشخصي")
    val changedFrom = Words("{}, now {}", "{}، والآن {}")
    fun profileField(name: String) = when (name) { "birth_date" -> born; "treatment_type" -> treatment; "cycler_model" -> cyclerModel; else -> this.name }
    val leavePatient = Words("End my access to this patient", "إنهاء وصولي إلى هذا المريض")
    val leavePatientAsk = Words("End your access to this patient? Only the patient can give it back.", "هل تريد إنهاء وصولك إلى هذا المريض؟ المريض وحده يستطيع إعادته.")

    val noPlan = Words("No plan written yet.", "لا توجد خطة مكتوبة بعد.")
    val earlierPlans = Words("Earlier plans", "الخطط السابقة")
    val newPlan = Words("Write a new plan", "كتابة خطة جديدة")
    val plan = Words("Plan", "الخطة")
    val planStart = Words("From (day/month/year)", "من (يوم/شهر/سنة)")
    val savePlan = Words("Save plan", "حفظ الخطة")
    val note = Words("Note", "ملاحظة")
    val noNotes = Words("No notes yet.", "لا توجد ملاحظات بعد.")
    val writeNote = Words("Write a note", "كتابة ملاحظة")
    val saveNote = Words("Save note", "حفظ الملاحظة")
    val changeNote = Words("Change this note", "تغيير هذه الملاحظة")
    val patientMayRead = Words("The patient may read this note", "يمكن للمريض قراءة هذه الملاحظة")
    val patientReads = Words("The patient can read this", "يمكن للمريض قراءة هذه")
    val earlierText = Words("Earlier text", "النص السابق")
    val earlierKept = Words("The earlier text is kept.", "يُحتفظ بالنص السابق.")

    val markReviewed = Words("Mark as reviewed", "وضع علامة تمت المراجعة")
    val markedReviewed = Words("Marked as reviewed.", "تم وضع علامة المراجعة.")
    val notConfirmed = Words("The patient has not confirmed these values. They may be wrong and are left out of the trends.", "لم يؤكد المريض هذه القيم. قد تكون خاطئة، وهي مستبعدة من المؤشرات.")
    val confirmedBy = Words("Confirmed by {} on {}.", "أكّدها {} في {}.")
    val reviewedBy = Words("Reviewed by {} on {}.", "راجعها {} في {}.")
    val photoDeleted = Words("A photo was deleted when its storage period ended.", "حُذفت صورة عند انتهاء مدة حفظها.")
    val readAs = Words("Read from the photo: {}", "قُرئت من الصورة: {}")
    val typedByHand = Words("Typed, not read from a photo", "كُتبت يدويًا ولم تُقرأ من صورة")
    val questions = Words("Questions", "الأسئلة")
    val askQuestion = Words("Ask the patient a question", "طرح سؤال على المريض")
    val questionToPatient = Words("Question to the patient", "سؤال إلى المريض")
    val questionHint = Words("Do not use this for anything urgent. The patient may see it hours later.", "لا تستخدم هذا لأي أمر عاجل. قد يراه المريض بعد ساعات.")
    val sendQuestion = Words("Send question", "إرسال السؤال")
    val questionSent = Words("Your question is sent.", "تم إرسال سؤالك.")
    val noAnswer = Words("No answer yet", "لا إجابة بعد")

    val trends = Words("Trends", "المؤشرات")
    val trendsText = Words("Fluid removed, blood pressure, weight, temperature", "السائل المُزال وضغط الدم والوزن ودرجة الحرارة")
    val days30 = Words("30 days", "30 يومًا")
    val days90 = Words("90 days", "90 يومًا")
    val year = Words("1 year", "سنة واحدة")
    val wholePeriod = Words("Everything", "كل الفترة")
    val fluidEachDay = Words("Fluid removed each day", "السائل المُزال كل يوم")
    val bloodPressure = Words("Blood pressure", "ضغط الدم")
    val weight = Words("Weight", "الوزن")
    val temperature = Words("Temperature", "درجة الحرارة")
    val pressureHint = Words("Filled dot: upper value. Open dot: lower value.", "النقطة الممتلئة: القيمة العليا. النقطة المفرغة: القيمة السفلى.")
    val noValues = Words("No confirmed values in this period.", "لا توجد قيم مؤكدة في هذه الفترة.")
    val trendsHint = Words("Only confirmed values are drawn. No normal range is shown because a clinician has not set one. A positive amount means fluid was removed.", "تُرسم القيم المؤكدة فقط. لا يظهر نطاق طبيعي لأن طبيبًا مختصًا لم يحدده. القيمة الموجبة تعني أن السائل أُزيل من الجسم.")
    val showList = Words("Show as a table", "عرض كجدول")
    val hideList = Words("Hide the table", "إخفاء الجدول")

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
