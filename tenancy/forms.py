import re

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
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
MIN_TEMPORARY_PASSWORD_LENGTH = 12


class FirstSaccoAdminForm(forms.Form):
    email = forms.EmailField(max_length=254, label="Email address")
    full_name = forms.CharField(
        max_length=200, required=False, label="Full name"
    )
    temporary_password = forms.CharField(
        required=False,
        strip=False,
        label="Temporary password",
        widget=forms.PasswordInput(
            render_value=False, attrs={"autocomplete": "new-password"}
        ),
    )
    temporary_password_confirm = forms.CharField(
        required=False,
        strip=False,
        label="Confirm temporary password",
        widget=forms.PasswordInput(
            render_value=False, attrs={"autocomplete": "new-password"}
        ),
    )

    def clean_email(self):
        email = self.cleaned_data["email"]
        return get_user_model().objects.normalize_email(email).strip().lower()

    def clean(self):
        cleaned = super().clean()
        email = cleaned.get("email")

        self.existing_account = False

        if not email:
            return cleaned

        user_model = get_user_model()

        if user_model.objects.filter(email=email).exists():
            # Existing account: it is reused unchanged, so the name and
            # password fields are ignored. The view re-checks eligibility
            # under a database lock.
            self.existing_account = True
            return cleaned

        full_name = (cleaned.get("full_name") or "").strip()
        password = cleaned.get("temporary_password") or ""
        confirm = cleaned.get("temporary_password_confirm") or ""

        if not full_name:
            self.add_error("full_name", "Enter the full name for the new account.")

        if not password:
            self.add_error("temporary_password", "Enter a temporary password.")
        elif password != confirm:
            self.add_error(
                "temporary_password_confirm", "The two passwords do not match."
            )
        elif len(password) < MIN_TEMPORARY_PASSWORD_LENGTH:
            self.add_error(
                "temporary_password",
                "The temporary password must be at least "
                f"{MIN_TEMPORARY_PASSWORD_LENGTH} characters long.",
            )
        else:
            candidate = user_model(email=email, full_name=full_name)
            try:
                validate_password(password, user=candidate)
            except ValidationError as error:
                self.add_error("temporary_password", error)

        cleaned["full_name"] = full_name
        return cleaned
    
    
    
    