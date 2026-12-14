from django import forms
from django.utils import timezone

from hub.models import Subject

from .models import JobPost, default_expiry


class JobPostForm(forms.ModelForm):
    subject = forms.ModelChoiceField(
        label="Somo",
        queryset=Subject.objects.none(),
        to_field_name="slug",
        empty_label="Chagua somo",
        widget=forms.Select(attrs={"class": "field-input"}),
        help_text="Somo linalohitajika kwa tangazo hili.",
    )

    class Meta:
        model = JobPost
        fields = [
            "title",
            "level",
            "classes",
            "region",
            "district",
            "employment_type",
            "salary_min",
            "salary_max",
            "salary_period",
            "start_date",
            "description",
            "requirements",
            "max_applicants",
            "expires_on",
        ]
        widgets = {
            "title": forms.TextInput(
                attrs={
                    "class": "field-input",
                    "placeholder": "Mf. Nahitaji mwalimu wa Hesabu",
                }
            ),
            "level": forms.Select(attrs={"class": "field-input"}),
            "classes": forms.TextInput(
                attrs={
                    "class": "field-input",
                    "placeholder": "Mf. Darasa la 5 - 7 au Form I - IV",
                }
            ),
            "region": forms.TextInput(
                attrs={
                    "class": "field-input",
                    "placeholder": "Mf. Dodoma",
                    "list": "ajira-region-options",
                }
            ),
            "district": forms.TextInput(
                attrs={
                    "class": "field-input",
                    "placeholder": "Mf. Mpwapwa",
                    "list": "ajira-district-options",
                }
            ),
            "employment_type": forms.Select(attrs={"class": "field-input"}),
            "salary_min": forms.NumberInput(
                attrs={"class": "field-input", "placeholder": "200000", "min": 0}
            ),
            "salary_max": forms.NumberInput(
                attrs={"class": "field-input", "placeholder": "350000", "min": 0}
            ),
            "salary_period": forms.Select(attrs={"class": "field-input"}),
            "start_date": forms.DateInput(
                attrs={"class": "field-input", "type": "date"}
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "field-input field-textarea",
                    "rows": 4,
                    "placeholder": "Maelezo ya kazi, mazingira ya shule, n.k.",
                }
            ),
            "requirements": forms.Textarea(
                attrs={
                    "class": "field-input field-textarea",
                    "rows": 3,
                    "placeholder": "Mf. Diploma ya Ualimu, uzoefu wa miaka 2, CBT.",
                }
            ),
            "max_applicants": forms.NumberInput(
                attrs={"class": "field-input", "min": 1, "max": 100}
            ),
            "expires_on": forms.DateInput(
                attrs={"class": "field-input", "type": "date"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["subject"].queryset = Subject.objects.filter(
            is_active=True
        ).order_by("order", "name")
        if self.instance.pk:
            self.fields["subject"].initial = self.instance.subject_slug
        elif not self.is_bound:
            self.fields["expires_on"].initial = default_expiry()

    def clean(self):
        cleaned = super().clean()
        low = cleaned.get("salary_min")
        high = cleaned.get("salary_max")
        if low and high and high < low:
            self.add_error("salary_max", "Mshahara wa juu usiwe chini ya wa chini.")
        expires_on = cleaned.get("expires_on")
        if expires_on and expires_on < timezone.localdate():
            self.add_error("expires_on", "Tarehe ya kufunga haiwezi kuwa nyuma.")
        return cleaned

    def save(self, commit=True):
        post = super().save(commit=False)
        subject = self.cleaned_data.get("subject")
        if subject:
            post.subject_name = subject.name
            post.subject_slug = subject.slug
        if commit:
            post.save()
            self.save_m2m()
        return post


class ApplicationForm(forms.Form):
    message = forms.CharField(
        label="Ujumbe kwa mkuu wa shule (si lazima)",
        required=False,
        max_length=1200,
        widget=forms.Textarea(
            attrs={
                "class": "field-input field-textarea",
                "rows": 3,
                "placeholder": "Mf. Niko tayari kuanza kesho, nina uzoefu wa CBT.",
            }
        ),
    )
    confirm = forms.BooleanField(
        label="Nathibitisha kwamba niko tayari kufanya kazi kwa tangazo hili.",
        widget=forms.CheckboxInput(attrs={"class": "checkbox-input"}),
    )
