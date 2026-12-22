from datetime import timedelta

from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class DateInput(forms.DateInput):
    input_type = "date"

    def __init__(self):
        super().__init__(format="%Y-%m-%d")


def area(rows=3):
    return forms.Textarea(attrs={"rows": rows})


class CodeForm(forms.Form):
    code = forms.CharField(label=_("Code from the patient"), max_length=20,
                           widget=forms.TextInput(attrs={"dir": "ltr", "autocomplete": "off"}))
    organization = forms.ChoiceField(label=_("You ask on behalf of"))

    def __init__(self, *args, organizations, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["organization"].choices = [(name, name) for name in organizations]


class QuestionForm(forms.Form):
    question = forms.CharField(label=_("Question to the patient"), max_length=1000, widget=area())


class NoteForm(forms.Form):
    text = forms.CharField(label=_("Note"), max_length=5000, widget=area())
    shared = forms.BooleanField(label=_("The patient may read this note"), required=False)


class PlanForm(forms.Form):
    treatment_type = forms.ChoiceField(label=_("Treatment"), choices=[("apd", "APD"), ("capd", "CAPD")])
    starts_on = forms.DateField(label=_("From"), widget=DateInput())
    text = forms.CharField(label=_("Plan"), max_length=5000, widget=area(5))


class PeriodForm(forms.Form):
    PERIODS = [("30", _("30 days")), ("90", _("90 days")), ("365", _("1 year")), ("all", _("Everything")),
               ("own", _("Own dates"))]
    period = forms.ChoiceField(label=_("Period"), choices=PERIODS, required=False)
    since = forms.DateField(label=_("From"), widget=DateInput(), required=False)
    until = forms.DateField(label=_("To"), widget=DateInput(), required=False)

    def dates(self):
        """(since, until). Anything unusable falls back to 30 days."""
        data = self.cleaned_data if self.is_valid() else {}
        period = data.get("period") or "30"
        if period == "own":
            return data.get("since"), data.get("until")
        if period == "all":
            return None, None
        return timezone.localdate() - timedelta(days=int(period) - 1), None
