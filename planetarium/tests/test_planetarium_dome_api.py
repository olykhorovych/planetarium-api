from django.contrib.auth import get_user_model
from django.test import TestCase

from rest_framework.test import APIClient
from rest_framework.reverse import reverse
from rest_framework import status

from planetarium.models import PlanetariumDome
from planetarium.serializers import PlanetariumDomeSerializer


PLANETARIUM_DOME_URL = reverse("planetarium:planetariumdome-list")


def sample_planetarium_dome(**params):
    defaults = {
        "name": "Test Planetarium Dome",
        "rows": 10,
        "seats_in_row": 20,
    }
    defaults.update(params)
    return PlanetariumDome.objects.create(**defaults)


class UnauthenticatedPlanetariumDomeApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_auth_required(self):
        res = self.client.get(PLANETARIUM_DOME_URL)

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)


class AuthenticatedPlanetariumDomeApiTests(TestCase):

    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            email="test.user@planetarium.com",
            password="test1234"
        )
        self.client.force_authenticate(user=self.user)

    def test_planetarium_dome_list(self):
        sample_planetarium_dome()

        res = self.client.get(PLANETARIUM_DOME_URL)

        self.assertEqual(res.status_code, status.HTTP_200_OK)

        planetarium_domes = PlanetariumDome.objects.all()
        serializer = PlanetariumDomeSerializer(planetarium_domes, many=True)

        self.assertEqual(res.data, serializer.data)

    def test_create_planetarium_dome_forbidden(self):

        data = {
            "name": "Test Planetarium Dome",
            "rows": 10,
            "seats_in_row": 20,
        }

        res = self.client.post(PLANETARIUM_DOME_URL, data)

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)


class AdminPlanetariumDomeApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            email="test.user@planetarium.com",
            password="test1234",
            is_staff=True,
        )
        self.client.force_authenticate(self.user)

    def test_create_planetarium_dome(self):
        data = {
            "name": "Test Planetarium Dome",
            "rows": 10,
            "seats_in_row": 20,
        }

        res = self.client.post(PLANETARIUM_DOME_URL, data)

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        planetarium_dome = PlanetariumDome.objects.get(id=res.data["id"])
        serializer = PlanetariumDomeSerializer(planetarium_dome)

        self.assertEqual(res.data, serializer.data)
