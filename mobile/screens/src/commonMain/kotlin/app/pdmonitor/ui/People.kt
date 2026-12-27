package app.pdmonitor.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.size
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.pdmonitor.core.Invitation
import app.pdmonitor.core.Note
import app.pdmonitor.core.Plan
import app.pdmonitor.core.Relationship

@Composable
fun PeoplePage() {
    val patient = LocalModel.current.user?.isPatient ?: return
    PageFrame(if (patient) T.whoSees() else T.helping()) { if (patient) MyTeam() else MyPatients() }
}

@Composable
private fun MyTeam() {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    val action = rememberAction()
    var made by remember { mutableStateOf<Invitation?>(null) }
    Text(T.whoSeesText())
    Load(load = { model.api.relationships() to model.api.invitations() }) { (people, codes), again ->
        action.Error()
        val now = people.filter { it.status == "pending" || it.status == "active" }.sortedByDescending { it.status == "pending" }
        if (now.isEmpty()) Hint(T.nobody())
        now.forEach { person -> PersonCard(person, action, again) }

        val fresh = made
        if (fresh != null) CodeCard(fresh) { made = null; again() } else {
            BigButton(T.inviteDoctor(), busy = action.busy) { action.run { made = model.api.invite("doctor") } }
            SecondButton(T.inviteCaregiver(), !action.busy) { action.run { made = model.api.invite("caregiver") } }
        }
        val open = codes.filter { it.id != fresh?.id }
        if (open.isNotEmpty()) Heading(T.codesOpen())
        open.forEach { code ->
            Block {
                Text(T.codeUntil(role(code.role), date(code.expiresAt, withTime = true)))
                PlainButton(T.cancelCode(), !action.busy, danger = true) { action.run { model.api.cancelInvitation(code.id); again() } }
            }
        }
        OpenCard(T.notesTitle(), null) { navigator.open(Screen.Notes) }
        val past = people - now.toSet()
        if (past.isNotEmpty()) Heading(T.past())
        past.forEach { person -> Block { Text(person.member.name, style = MaterialTheme.typography.titleMedium); History(person) } }
    }
}

@Composable
private fun role(name: String) = if (name == "doctor") T.doctor() else T.caregiverRole()

@Composable
private fun PersonCard(person: Relationship, action: Action, again: () -> Unit) {
    val model = LocalModel.current
    val asks = person.status == "pending"
    var mayConfirm by rememberSaveable(person.id) { mutableStateOf(false) }
    var stopping by remember { mutableStateOf(false) }
    Block(color = if (asks) WarnPale else Color.White) {
        Tag(T.access(person.status)(), if (asks) Warn else Good, if (asks) Color.White else GoodPale)
        Text(person.member.name, style = MaterialTheme.typography.titleMedium)
        Hint(listOfNotNull(role(person.role), person.member.specialty, person.member.organization).filter { it.isNotEmpty() }.joinToString(if (LocalArabic.current) "، " else ", "))
        person.member.verified?.let { Tag(if (it) T.verified() else T.notVerified(), if (it) Good else Bad, if (it) GoodPale else BadPale) }
        if (asks) {
            Text(if (person.role == "doctor") T.doctorSees() else T.caregiverSees())
            if (person.role == "caregiver") Tick(T.mayConfirm(), mayConfirm) { mayConfirm = it }
            BigButton(T.allow(), busy = action.busy) { action.run { model.api.approve(person.id, if (person.role == "caregiver") mayConfirm else null); again() } }
            SecondButton(T.refuse(), !action.busy) { action.run { model.api.decline(person.id); again() } }
        } else {
            if (person.role == "caregiver") Hint(if (person.mayConfirm) T.confirmsYes() else T.confirmsNo())
            History(person)
            SecondButton(T.stopAccess(), !action.busy, danger = true) { stopping = true }
        }
    }
    if (stopping) Ask(T.stopAsk(person.member.name), T.stopAccess(), close = { stopping = false }) { action.run { model.api.endAccess(person.id); again() } }
}

@Composable
private fun History(person: Relationship) = Hint(person.history.map { "${T.access(it.event)()}: ${date(it.at)}" }.joinToString("\n"))

@Composable
private fun CodeCard(invitation: Invitation, close: () -> Unit) = Block {
    Heading(T.codeTitle())
    Text(
        invitation.code, Modifier.fillMaxWidth(),
        style = TextStyle(fontFamily = FontFamily.Monospace, fontSize = 30.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center, textDirection = TextDirection.Ltr),
    )
    QrCode(invitation.qrSvg, Modifier.align(Alignment.CenterHorizontally))
    Text(T.codeText(date(invitation.expiresAt, withTime = true)))
    SecondButton(T.done(), action = close)
}

/** Draws the server's QR picture: one path of horizontal strokes, one unit high. */
@Composable
private fun QrCode(svg: String, modifier: Modifier) {
    val (path, side) = remember(svg) {
        val lines = Regex("""class="qrline"[^>]* d="([^"]+)"""").find(svg)?.groupValues?.get(1).orEmpty()
        val side = Regex("""M0 0h([0-9]+)""").find(svg)?.groupValues?.get(1)?.toFloatOrNull() ?: 0f
        PathParser().parsePathString(lines).toPath() to side
    }
    if (side > 0) Canvas(modifier.size(200.dp).background(Color.White)) {
        scale(size.width / side, Offset.Zero) { drawPath(path, Color.Black, style = Stroke(1f)) }
    }
}


@Composable
private fun MyPatients() {
    val model = LocalModel.current
    val action = rememberAction()
    var code by rememberText()
    Load(load = { model.api.relationships() }) { people, again ->
        people.filter { it.status == "active" || it.status == "pending" }.forEach { person ->
            var stopping by remember(person.id) { mutableStateOf(false) }
            val name = person.patientName ?: T.waitingPatient()
            Block {
                Text(name, style = MaterialTheme.typography.titleMedium)
                History(person)
                PlainButton(T.stopHelping(), !action.busy, danger = true) { stopping = true }
            }
            if (stopping) Ask(T.stopHelpingAsk(name), T.stopHelping(), close = { stopping = false }) { action.run { model.api.endAccess(person.id); again() } }
        }
        Block {
            Heading(T.enterCode())
            Hint(T.noPatients())
            TextBox(T.code(), code, { code = it.uppercase() }, latin = true)
            action.Error()
            BigButton(T.askAccess(), code.isNotBlank(), action.busy) { action.run { model.api.useInvitation(code.trim()); code = ""; again() } }
        }
    }
}

@Composable
fun NotesPage() {
    val model = LocalModel.current
    val navigator = LocalNavigator.current
    PageFrame(T.notesTitle(), navigator::back) {
        Load(load = {
            val patient = model.api.profile().id
            model.api.plans(patient) to model.api.notes(patient)
        }) { (plans: List<Plan>, notes: List<Note>), _ ->
            if (plans.isEmpty() && notes.isEmpty()) Hint(T.none())
            plans.firstOrNull()?.let { plan ->
                Heading(T.planTitle())
                Block { Text(plan.text); Hint(T.planFrom(date(plan.startsOn), plan.author?.name.orEmpty())) }
            }
            if (notes.isNotEmpty()) Heading(T.notes())
            notes.forEach { note -> note.versions.firstOrNull()?.let { Block { Text(it.text); Hint("${note.author?.name.orEmpty()}, ${date(it.at)}") } } }
        }
    }
}
