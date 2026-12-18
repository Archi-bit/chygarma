from django.contrib.auth.models import AbstractUser
from django.contrib.auth.validators import ASCIIUsernameValidator
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower
from .managers import AccountManager


class User(AbstractUser):
    REQUIRED_FIELDS = ["email", "display_name"]
    objects = AccountManager()

    username = models.CharField(
        max_length=40,
        unique=True,
        validators=[
            ASCIIUsernameValidator(),
            RegexValidator(
                r"\A\.{1,2}\Z", inverse_match=True, message="Choose a different username."
            ),
        ],
    )
    email = models.EmailField()
    display_name = models.CharField(max_length=100)
    bio = models.TextField(max_length=2000, blank=True)
    avatar = models.ImageField(upload_to="avatars/", blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("email"), name="accounts_unique_email_ci"),
            models.UniqueConstraint(Lower("username"), name="accounts_unique_username_ci"),
        ]

    def __str__(self):
        return self.username


class AuthAttempt(models.Model):
    key = models.CharField(max_length=64, primary_key=True)
    window_start = models.DateTimeField()
    count = models.PositiveIntegerField(default=0)

    class Meta:
        indexes = [models.Index(fields=["window_start"])]
