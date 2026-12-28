import os
import tempfile

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from PIL import Image
from rest_framework import status
from rest_framework.reverse import reverse
from rest_framework.test import APIClient

from planetarium.models import (
    AstronomyShow,
    PlanetariumDome,
    ShowSession,
    ShowTheme,
)
from planetarium.serializers import (
    AstronomyShowDetailSerializer,
    AstronomyShowListSerializer,
)

ASTRONOMY_SHOW_URL = reverse('planetarium:astronomyshow-list')

SHOW_SESSION_URL = reverse('planetarium:showsession-list')


def get_detail_url(astronomy_show_id):
    return reverse(
        'planetarium:astronomyshow-detail',
        args=[astronomy_show_id]
    )


def get_image_upload_url(astronomy_show_id):
    return reverse(
        "planetarium:astronomyshow-upload-image",
        args=[astronomy_show_id]
    )


def sample_show_theme(**params):
    defaults = {
        "name": "planets",
    }
    defaults.update(params)
    return ShowTheme.objects.create(**defaults)


def sample_planetarium_dome(**params):
    defaults = {
        "name": "planetarium",
        "rows": 10,
        "seats_in_row": 20,
    }
    defaults.update(params)
    return PlanetariumDome.objects.create(**defaults)


def sample_astronomy_show(**params):
    defaults = {
        "title": "Test Astronomy Show",
        "description": "Test Astronomy Show",
        "image": None,
    }
    defaults.update(params)
    return AstronomyShow.objects.create(**defaults)


class UnauthenticatedAstronomyShowApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_auth_required(self):
        res = self.client.get(ASTRONOMY_SHOW_URL)

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)


class AuthenticatedAstronomyShowApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            email='test.user@planetarium.com',
            password='test1234'
        )
        self.client.force_authenticate(user=self.user)

    def test_astronomy_show_list(self):
        sample_astronomy_show()

        astronomy_show_with_show_themes = sample_astronomy_show()

        show_theme_1 = sample_show_theme()
        show_theme_2 = sample_show_theme(name="comets")
        astronomy_show_with_show_themes.show_themes.add(
            show_theme_1,
            show_theme_2,
        )

        res = self.client.get(ASTRONOMY_SHOW_URL)
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        astronomy_shows = AstronomyShow.objects.all()
        serializer = AstronomyShowListSerializer(astronomy_shows, many=True)

        self.assertEqual(res.data, serializer.data)

    def test_filter_by_show_themes(self):
        astronomy_show_without_show_themes = sample_astronomy_show()
        astronomy_show_with_show_themes_1 = sample_astronomy_show(
            title="Test Astronomy Show With Themes 1",
        )
        astronomy_show_with_show_themes_2 = sample_astronomy_show(
            title="Test Astronomy Show With Themes 2",
        )

        show_theme_1 = sample_show_theme()
        show_theme_2 = sample_show_theme(name="comets")

        astronomy_show_with_show_themes_1.show_themes.add(show_theme_1)
        astronomy_show_with_show_themes_2.show_themes.add(show_theme_2)

        res = self.client.get(
            ASTRONOMY_SHOW_URL,
            data={
                'show_themes': f"{show_theme_1.id},{show_theme_2.id}"
            },
        )

        serializer_without_show_themes = AstronomyShowListSerializer(
            astronomy_show_without_show_themes,
        )
        serializer_with_show_themes_1 = AstronomyShowListSerializer(
            astronomy_show_with_show_themes_1,
        )
        serializer_with_show_themes_2 = AstronomyShowListSerializer(
            astronomy_show_with_show_themes_2,
        )

        self.assertIn(serializer_with_show_themes_1.data, res.data)
        self.assertIn(serializer_with_show_themes_2.data, res.data)
        self.assertNotIn(serializer_without_show_themes.data, res.data)

    def test_filter_by_invalid_show_themes(self):
        res = self.client.get(
            ASTRONOMY_SHOW_URL,
            {"show_themes": "abc"}
        )

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            str(res.data["show_themes"]),
            "show_themes must be list[int] (ex. ?show_themes=1,2)"
        )

    def test_filter_by_title(self):
        default_astronomy_show = sample_astronomy_show()

        astronomy_show_with_title = sample_astronomy_show(
            title="Test Astronomy Show Title",
        )

        res = self.client.get(
            ASTRONOMY_SHOW_URL,
            data={
                "title": f"{astronomy_show_with_title.title}",
            },
        )

        serializer_default_astronomy_show = AstronomyShowListSerializer(
            default_astronomy_show,
        )
        serializer_astronomy_show_with_title = AstronomyShowListSerializer(
            astronomy_show_with_title,
        )

        self.assertNotIn(serializer_default_astronomy_show.data, res.data)
        self.assertIn(serializer_astronomy_show_with_title.data, res.data)

    def test_retrieve_astronomy_show(self):
        astronomy_show = sample_astronomy_show()
        show_theme = sample_show_theme()
        astronomy_show.show_themes.add(show_theme)

        url = get_detail_url(astronomy_show.id)

        res = self.client.get(url)

        serializer = AstronomyShowDetailSerializer(astronomy_show)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data, serializer.data)

    def test_create_astronomy_show_forbidden(self):
        payload = {
            "title": "Test Astronomy Show Title",
            "description": "Test Astronomy Show Description",
        }

        res = self.client.post(ASTRONOMY_SHOW_URL, payload)

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)


class AdminAstronomyShowApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            email="admin.user@planetarium.com",
            password="test1234",
            is_staff=True,
        )
        self.client.force_authenticate(user=self.user)

    def test_create_astronomy_show(self):
        show_theme_1 = sample_show_theme()
        show_theme_2 = sample_show_theme(name="comets")

        payload = {
            "title": "Test Astronomy Show Title",
            "description": "Test Astronomy Show Description",
            "show_themes": [show_theme_1.id, show_theme_2.id],
        }

        res = self.client.post(ASTRONOMY_SHOW_URL, payload)

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        astronomy_show = AstronomyShow.objects.get(id=res.data['id'])

        for key in {"title", "description"}:
            self.assertEqual(payload[key], getattr(astronomy_show, key))

        show_themes_ids = [
            astronomy_show.id for astronomy_show
            in astronomy_show.show_themes.all()
        ]

        self.assertEqual(payload["show_themes"], show_themes_ids)


class ImageUploadAstronomyShowApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_superuser(
            "admin@myproject.com", "password"
        )
        self.client.force_authenticate(self.user)
        self.show_theme = sample_show_theme()
        self.astronomy_show = sample_astronomy_show()
        self.astronomy_show.show_themes.add(self.show_theme)
        self.planetarium_dome = sample_planetarium_dome()
        self.show_session = ShowSession.objects.create(
            astronomy_show=self.astronomy_show,
            planetarium_dome=self.planetarium_dome,
            show_time=timezone.now(),
        )

    def tearDown(self):
        self.astronomy_show.image.delete()

    def test_upload_image_to_astronomy_show(self):
        """Test uploading an image to astronomy show"""
        url = get_image_upload_url(self.astronomy_show.id)
        with tempfile.NamedTemporaryFile(suffix=".jpg") as ntf:
            img = Image.new("RGB", (10, 10))
            img.save(ntf, format="JPEG")
            ntf.seek(0)
            res = self.client.post(url, {"image": ntf}, format="multipart")
        self.astronomy_show.refresh_from_db()

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("image", res.data)
        self.assertTrue(os.path.exists(self.astronomy_show.image.path))

    def test_upload_image_bad_request(self):
        """Test uploading an invalid image"""
        url = get_image_upload_url(self.astronomy_show.id)
        res = self.client.post(url, {"image": "not image"}, format="multipart")

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_post_image_to_astronomy_show_list(self):
        url = ASTRONOMY_SHOW_URL
        with tempfile.NamedTemporaryFile(suffix=".jpg") as ntf:
            img = Image.new("RGB", (10, 10))
            img.save(ntf, format="JPEG")
            ntf.seek(0)
            res = self.client.post(
                url,
                {
                    "title": "Title",
                    "description": "Description",
                    "show_themes": [self.show_theme.id],
                    "image": ntf,
                },
                format="multipart",
            )

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        astronomy_show = AstronomyShow.objects.get(title="Title")
        self.assertFalse(astronomy_show.image)

    def test_image_url_is_shown_on_astronomy_show_detail(self):
        url = get_image_upload_url(self.astronomy_show.id)
        with tempfile.NamedTemporaryFile(suffix=".jpg") as ntf:
            img = Image.new("RGB", (10, 10))
            img.save(ntf, format="JPEG")
            ntf.seek(0)
            self.client.post(url, {"image": ntf}, format="multipart")
        res = self.client.get(get_detail_url(self.astronomy_show.id))

        self.assertIsNotNone(res.data["image"])

    def test_image_url_is_shown_on_astronomy_show_list(self):
        url = get_image_upload_url(self.astronomy_show.id)
        with tempfile.NamedTemporaryFile(suffix=".jpg") as ntf:
            img = Image.new("RGB", (10, 10))
            img.save(ntf, format="JPEG")
            ntf.seek(0)
            self.client.post(url, {"image": ntf}, format="multipart")
        res = self.client.get(ASTRONOMY_SHOW_URL)

        self.assertIsNotNone(res.data[0]["image"])

    def test_image_url_is_shown_on_show_session_list(self):
        url = get_image_upload_url(self.astronomy_show.id)
        with tempfile.NamedTemporaryFile(suffix=".jpg") as ntf:
            img = Image.new("RGB", (10, 10))
            img.save(ntf, format="JPEG")
            ntf.seek(0)
            self.client.post(url, {"image": ntf}, format="multipart")
        res = self.client.get(SHOW_SESSION_URL)

        self.assertIsNotNone(res.data["results"][0]["astronomy_show_image"])
