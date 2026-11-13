from pathlib import Path

from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.db import transaction

from .models import District, Region, Resource, School, Subject, TeacherProfile

User = get_user_model()


class StyledAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(
        label="Barua pepe",
        widget=forms.EmailInput(
            attrs={
                "class": "field-input",
                "placeholder": "mwalimu@shule.ac.tz",
                "autocomplete": "email",
            }
        ),
    )
    password = forms.CharField(
        label="Nenosiri",
        widget=forms.PasswordInput(
            attrs={
                "class": "field-input",
                "placeholder": "Nenosiri lako",
                "autocomplete": "current-password",
            }
        ),
    )


class RegistrationForm(forms.Form):
    full_name = forms.CharField(
        label="Jina kamili",
        max_length=150,
        widget=forms.TextInput(
            attrs={"class": "field-input", "placeholder": "Mf. Neema John Mushi"}
        ),
    )
    email = forms.EmailField(
        label="Barua pepe",
        widget=forms.EmailInput(
            attrs={"class": "field-input", "placeholder": "mwalimu@shule.ac.tz"}
        ),
    )
    phone = forms.CharField(
        label="Namba ya simu",
        max_length=20,
        required=False,
        widget=forms.TextInput(
            attrs={"class": "field-input", "placeholder": "07XX XXX XXX"}
        ),
    )
    region = forms.ModelChoiceField(
        label="Mkoa",
        queryset=Region.objects.all(),
        empty_label="Chagua mkoa",
        widget=forms.Select(attrs={"class": "field-input", "id": "id_region"}),
    )
    district = forms.ModelChoiceField(
        label="Wilaya",
        queryset=District.objects.none(),
        empty_label="Chagua wilaya",
        widget=forms.Select(attrs={"class": "field-input", "id": "id_district"}),
    )
    school_name = forms.CharField(
        label="Shule",
        max_length=200,
        widget=forms.TextInput(
            attrs={
                "class": "field-input",
                "placeholder": "Anza kuandika jina la shule...",
                "id": "id_school_name",
                "autocomplete": "off",
            }
        ),
    )
    school_id = forms.IntegerField(required=False, widget=forms.HiddenInput())
    subjects = forms.ModelMultipleChoiceField(
        label="Masomo unayofundisha",
        queryset=Subject.objects.filter(is_active=True),
        widget=forms.CheckboxSelectMultiple(attrs={"class": "subject-checks"}),
        required=True,
        help_text="Chagua angalau somo moja. Utaona notes na papers za masomo yako pekee.",
    )
    password1 = forms.CharField(
        label="Nenosiri",
        min_length=8,
        widget=forms.PasswordInput(
            attrs={"class": "field-input", "placeholder": "Angalau herufi 8"}
        ),
    )
    password2 = forms.CharField(
        label="Rudia nenosiri",
        widget=forms.PasswordInput(
            attrs={"class": "field-input", "placeholder": "Rudia nenosiri"}
        ),
    )
    terms = forms.BooleanField(
        label="Nakubali kushiriki kwa heshima na kusaidia walimu wengine.",
        widget=forms.CheckboxInput(attrs={"class": "checkbox-input"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        region_id = None
        if self.is_bound:
            region_id = self.data.get("region")
        elif self.initial.get("region"):
            region_id = getattr(self.initial["region"], "pk", self.initial["region"])
        if region_id:
            self.fields["district"].queryset = District.objects.filter(
                region_id=region_id
            ).order_by("name")
        else:
            self.fields["district"].queryset = District.objects.none()

    def clean_email(self):
        email = self.cleaned_data["email"].lower().strip()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Barua pepe hii tayari imesajiliwa.")
        return email

    def clean_school_name(self):
        return self.cleaned_data["school_name"].strip()

    def clean_subjects(self):
        subjects = self.cleaned_data.get("subjects")
        if not subjects:
            raise forms.ValidationError("Chagua angalau somo moja unalofundisha.")
        return subjects

    def clean(self):
        cleaned = super().clean()
        region = cleaned.get("region")
        district = cleaned.get("district")
        if region and district and district.region_id != region.pk:
            self.add_error("district", "Wilaya uliyochagua haipo kwenye mkoa huo.")
        if cleaned.get("password1") != cleaned.get("password2"):
            self.add_error("password2", "Manenosiri hayafanani.")
        return cleaned

    @transaction.atomic
    def save(self):
        cleaned = self.cleaned_data
        user = User.objects.create_user(
            username=cleaned["email"],
            email=cleaned["email"],
            password=cleaned["password1"],
        )
        school = None
        school_id = cleaned.get("school_id")
        if school_id:
            school = School.objects.filter(pk=school_id).first()
        profile = TeacherProfile.objects.create(
            user=user,
            full_name=cleaned["full_name"],
            phone=cleaned.get("phone", ""),
            region=cleaned["region"],
            district=cleaned["district"],
            school=school,
            school_name="" if school else cleaned["school_name"],
        )
        profile.subjects_taught.set(cleaned.get("subjects") or [])
        return user


class TeacherProfileForm(forms.ModelForm):
    school_name_input = forms.CharField(
        label="Shule",
        max_length=200,
        required=False,
        widget=forms.TextInput(
            attrs={
                "class": "field-input",
                "id": "id_school_name",
                "autocomplete": "off",
                "placeholder": "Anza kuandika jina la shule...",
            }
        ),
    )
    school_id = forms.IntegerField(required=False, widget=forms.HiddenInput())

    class Meta:
        model = TeacherProfile
        fields = ["full_name", "phone", "region", "district", "bio", "subjects_taught"]
        widgets = {
            "full_name": forms.TextInput(attrs={"class": "field-input"}),
            "phone": forms.TextInput(attrs={"class": "field-input"}),
            "region": forms.Select(attrs={"class": "field-input", "id": "id_region"}),
            "district": forms.Select(attrs={"class": "field-input", "id": "id_district"}),
            "bio": forms.TextInput(
                attrs={
                    "class": "field-input",
                    "placeholder": "Mfano: Mwalimu wa Chemistry mwenye uzoefu wa miaka 8.",
                    "maxlength": "220",
                }
            ),
            "subjects_taught": forms.CheckboxSelectMultiple(
                attrs={"class": "subject-checks"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        region = None
        if self.is_bound:
            region_id = self.data.get("region")
            if region_id:
                self.fields["district"].queryset = District.objects.filter(
                    region_id=region_id
                ).order_by("name")
        elif self.instance.pk:
            region = self.instance.region
            self.fields["district"].queryset = District.objects.filter(
                region=region
            ).order_by("name")
            self.fields["school_name_input"].initial = self.instance.school_display
            self.fields["school_id"].initial = self.instance.school_id
        else:
            self.fields["district"].queryset = District.objects.none()
        if self.instance.pk:
            self.fields["bio"].initial = self.instance.bio

    def clean(self):
        cleaned = super().clean()
        region = cleaned.get("region")
        district = cleaned.get("district")
        if region and district and district.region_id != region.pk:
            self.add_error("district", "Wilaya uliyochagua haipo kwenye mkoa huo.")
        return cleaned

    def save(self, commit=True):
        profile = super().save(commit=False)
        school_id = self.cleaned_data.get("school_id")
        school = School.objects.filter(pk=school_id).first() if school_id else None
        if school:
            profile.school = school
            profile.school_name = ""
        else:
            profile.school = None
            profile.school_name = self.cleaned_data.get("school_name_input", "").strip()
        if commit:
            profile.save()
            self.save_m2m()
        return profile


class ResourceForm(forms.ModelForm):
    class Meta:
        model = Resource
        fields = [
            "subject",
            "kind",
            "title",
            "description",
            "form",
            "year",
            "term",
            "exam_type",
            "file",
        ]
        widgets = {
            "subject": forms.Select(attrs={"class": "field-input"}),
            "kind": forms.RadioSelect(attrs={"class": "kind-radio"}),
            "title": forms.TextInput(
                attrs={
                    "class": "field-input",
                    "placeholder": "Mf. Chemistry Mock 2026 — Kigoma",
                }
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "field-input field-textarea",
                    "rows": 3,
                    "placeholder": "Maelezo mafupi: somo, mada, au mtihani unahusu nini...",
                }
            ),
            "form": forms.Select(attrs={"class": "field-input"}),
            "year": forms.NumberInput(
                attrs={"class": "field-input", "placeholder": "2026"}
            ),
            "term": forms.Select(attrs={"class": "field-input"}),
            "exam_type": forms.Select(attrs={"class": "field-input"}),
            "file": forms.ClearableFileInput(
                attrs={"class": "file-input", "id": "id_file"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["subject"].queryset = Subject.objects.filter(is_active=True)
        self.fields["year"].required = False
        self.fields["term"].required = False
        self.fields["exam_type"].required = False
        self.fields["description"].required = False

    def clean_file(self):
        uploaded = self.cleaned_data.get("file")
        if not uploaded:
            return uploaded
        ext = Path(uploaded.name).suffix.lower()
        if ext not in settings.ALLOWED_UPLOAD_EXTENSIONS:
            allowed = ", ".join(settings.ALLOWED_UPLOAD_EXTENSIONS)
            raise forms.ValidationError(
                f"Aina hii ya faili hairuhusiwi. Tumia: {allowed}"
            )
        if uploaded.size > settings.MAX_UPLOAD_MB * 1024 * 1024:
            raise forms.ValidationError(
                f"Faili ni kubwa mno. Kiwango cha juu ni {settings.MAX_UPLOAD_MB} MB."
            )
        return uploaded

    def clean(self):
        cleaned = super().clean()
        kind = cleaned.get("kind")
        if kind == Resource.Kind.PAPER and not cleaned.get("exam_type"):
            cleaned["exam_type"] = Resource.ExamType.OTHER
        return cleaned
