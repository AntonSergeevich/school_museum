from django import forms

from museum.models import Document, Exhibit, Hall, Person


class StudioForm(forms.ModelForm):
    """Поля с понятными подсказками; картинки — через зону перетаскивания (studio.js)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            if isinstance(f.widget, forms.Textarea):
                f.widget.attrs.setdefault("rows", 6)
            if isinstance(f.widget, (forms.ClearableFileInput, forms.FileInput)):
                f.widget = forms.FileInput(attrs={"accept": "image/*" if isinstance(f, forms.ImageField) else ""})


class ExhibitForm(StudioForm):
    class Meta:
        model = Exhibit
        fields = ["title", "hall", "period", "short", "description", "image", "inventory_number",
                  "provenance", "is_published", "is_featured", "sky_silhouette", "pd_consent"]
        widgets = {"short": forms.Textarea(attrs={"rows": 2}), "description": forms.Textarea(attrs={"rows": 10})}
        help_texts = {"short": "Одно-два предложения: их видно на карточке в списке экспонатов."}


class PersonForm(StudioForm):
    class Meta:
        model = Person
        fields = ["full_name", "rank", "birth_date", "birth_place", "portrait", "awards", "biography",
                  "group", "publication_checked", "is_published"]
        widgets = {"awards": forms.Textarea(attrs={"rows": 3}), "biography": forms.Textarea(attrs={"rows": 14})}

    def clean(self):
        data = super().clean()
        if data.get("is_published") and not data.get("publication_checked"):
            self.add_error("publication_checked", "Чтобы опубликовать, отметьте, что публикация согласована.")
        return data


class HallForm(StudioForm):
    class Meta:
        model = Hall
        fields = ["title", "subtitle", "flight_code", "description", "cover", "is_published"]


class DocumentForm(StudioForm):
    class Meta:
        model = Document
        fields = ["title", "category", "topic", "is_published"]
