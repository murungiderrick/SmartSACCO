import re

from django import forms

from tenancy.models import NAME_PATTERN, SHORT_CODE_PATTERN, Sacco


class SaccoRegistrationForm(forms.Form):
    name = forms.CharField(max_length=200, label="SACCO name")
    short_code = forms.CharField(max_length=30, label="Short code")

    def clean_name(self):
        # CharField has already stripped leading and trailing spaces.
        name = self.cleaned_data["name"]

        if not re.fullmatch(NAME_PATTERN, name):
            raise forms.ValidationError(
                "The name contains characters that are not allowed."
            )

        if Sacco.objects.filter(name__iexact=name).exists():
            raise forms.ValidationError(
                "A SACCO with this name already exists."
            )

        return name

    def clean_short_code(self):
        short_code = self.cleaned_data["short_code"].lower()

        if not re.fullmatch(SHORT_CODE_PATTERN, short_code):
            raise forms.ValidationError(
                "Use lowercase letters and digits, with single hyphens "
                "between groups (for example: kampala-teachers)."
            )

        if Sacco.objects.filter(short_code=short_code).exists():
            raise forms.ValidationError(
                "A SACCO with this short code already exists."
            )

        return short_code