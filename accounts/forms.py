from django.contrib.auth.forms import PasswordChangeForm


class ForcedPasswordChangeForm(PasswordChangeForm):
    """Password change form used when a temporary password must be replaced.

    It checks the current password and applies Django's password
    validators (both inherited), refuses to keep the temporary password,
    and clears the must-change flag once the new password is saved.
    """

    def clean(self):
        cleaned_data = super().clean()

        old_password = cleaned_data.get("old_password")
        new_password = cleaned_data.get("new_password1")

        if old_password and new_password and old_password == new_password:
            self.add_error(
                "new_password1",
                "Choose a new password that is different from your "
                "current one.",
            )

        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.must_change_password = False

        if commit:
            user.save()

        return user