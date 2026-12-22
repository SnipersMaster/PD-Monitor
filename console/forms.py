import json

from django import forms
from django.utils.translation import gettext_lazy as _

from dashboard.forms import DateInput, area
from records.models import FieldDefinition


class DecisionForm(forms.Form):
    decision = forms.ChoiceField(label=_("Decision"), widget=forms.RadioSelect, choices=[
        ("verified", _("Verify")), ("more_info", _("Ask for more information")), ("rejected", _("Reject"))])
    reason = forms.CharField(label=_("Reason"), help_text=_("The doctor sees this."), max_length=500, widget=area())
    source = forms.CharField(label=_("Register or source you checked"), max_length=200, required=False,
                             help_text=_("Needed to verify."))
    license_expires_on = forms.DateField(label=_("License valid until"), widget=DateInput(), required=False,
                                         help_text=_("Needed to verify."))


class ReasonForm(forms.Form):
    reason = forms.CharField(label=_("Reason"), max_length=500)


class AuditForm(forms.Form):
    account = forms.IntegerField(label=_("Account number"), required=False, min_value=1)
    patient = forms.IntegerField(label=_("Patient number"), required=False, min_value=1)
    action = forms.CharField(label=_("Action"), required=False, max_length=60)
    outcome = forms.ChoiceField(label=_("Outcome"), required=False,
                                choices=[("", _("All")), ("ok", "ok"), ("denied", "denied"), ("failed", "failed")])
    since = forms.DateField(label=_("From"), widget=DateInput(), required=False)
    until = forms.DateField(label=_("To"), widget=DateInput(), required=False)


class FieldForm(forms.ModelForm):
    class Meta:
        model = FieldDefinition
        fields = ["label_en", "label_ar", "required", "low", "high", "active"]
        labels = {
            "label_en": _("English label"), "label_ar": _("Arabic label"), "required": _("Must be filled in"),
            "low": _("Ask again below"), "high": _("Ask again above"), "active": _("In use"),
        }

    def clean(self):
        data = super().clean()
        low, high = data.get("low"), data.get("high")
        if low is not None and high is not None and low >= high:
            raise forms.ValidationError(_("The lower limit must be below the upper one."))
        return data


class RetentionForm(forms.Form):
    days = forms.IntegerField(label=_("Days to keep"), required=False, min_value=30, max_value=36500,
                              help_text=_("Empty: keep for ever."))


class ProfileForm(forms.Form):
    """A change makes a new version of the profile."""

    cycler_model = forms.CharField(label=_("APD machine model"), max_length=80, required=False,
                                   help_text=_("Empty: for any machine."))
    min_confidence = forms.FloatField(label=_("Flag values below this confidence"), min_value=0, max_value=1)
    layout = forms.CharField(label=_("Layout"), widget=forms.Textarea(attrs={"rows": 24, "class": "code", "dir": "ltr"}))

    def clean_layout(self):
        try:
            layout = json.loads(self.cleaned_data["layout"])
        except ValueError as error:
            raise forms.ValidationError(_("This is not valid JSON: %(error)s"), params={"error": error})
        problem = layout_problem(layout)
        if problem:
            raise forms.ValidationError(problem)
        return layout


def layout_problem(layout):
    """Catch mistakes here, before they stop every photo of this kind from being read."""
    import re

    if not isinstance(layout, dict):
        return _("The layout must be an object.")
    unknown = set(layout) - {"labels", "patterns", "table", "words", "largest"}
    if unknown:
        return _("Unknown part: %s") % ", ".join(sorted(unknown))
    keys = [*layout.get("labels", {}), *layout.get("patterns", {}), *layout.get("table", {}).get("columns", {})]
    if layout.get("largest"):
        keys.append(layout["largest"])
    known = set(FieldDefinition.objects.values_list("key", flat=True))
    wrong = [key for key in keys if key not in known and f"capd_{key}" not in known]
    if wrong:
        return _("Unknown field: %s") % ", ".join(wrong)
    for patterns in layout.get("patterns", {}).values():
        for pattern in patterns:
            try:
                if re.compile(pattern).groups < 1:
                    return _("Each pattern needs a group: %s") % pattern
            except re.error:
                return _("Not a valid pattern: %s") % pattern
    return None
