from django.contrib.auth import get_user_model
from django.test import TestCase

from rest_framework.test import APIClient
from rest_framework.reverse import reverse
from rest_framework import status

from planetarium.models import ShowTheme
from planetarium.serializers import ShowThemeSerializer


SHOW_THEME_URL = reverse("planetarium:showtheme-list")


def sample_show_theme(**params):
    defaults = {
        "name": "planets",
    }
    defaults.update(params)
    return ShowTheme.objects.create(**defaults)


class UnauthenticatedShowThemeApiTests(TestCase):
    def setUp(self) -> None:
        self.client = APIClient()

    def test_auth_required(self):
        res = self.client.get(SHOW_THEME_URL)

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)


class AuthenticatedShowThemeApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            email="test.user@planetarium.com",
            password="test1234"
        )
        self.client.force_authenticate(self.user)

    def test_show_themes_list(self):
        sample_show_theme()

        res = self.client.get(SHOW_THEME_URL)

        self.assertEqual(res.status_code, status.HTTP_200_OK)

        themes = ShowTheme.objects.all()
        serializer = ShowThemeSerializer(themes, many=True)

        self.assertEqual(res.data, serializer.data)

    def test_create_show_theme_forbidden(self):
        data = {"name": "planets"}

        res = self.client.post(SHOW_THEME_URL, data)

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)


class AdminShowThemeApiTests(TestCase):
    def setUp(self) -> None:
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            email="test.user@planetarium.com",
            password="test1234",
            is_staff=True,
        )
        self.client.force_authenticate(self.user)

    def test_create_show_theme(self):
        data = {"name": "planets"}
        res = self.client.post(SHOW_THEME_URL, data)

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        show_theme = ShowTheme.objects.get(id=res.data["id"])
        serializer = ShowThemeSerializer(show_theme)

        self.assertEqual(res.data, serializer.data)
