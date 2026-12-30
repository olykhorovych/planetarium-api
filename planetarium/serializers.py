from django.db import transaction, IntegrityError
from rest_framework import serializers
from rest_framework.validators import ValidationError

from planetarium.models import (
    AstronomyShow,
    PlanetariumDome,
    Reservation,
    ShowSession,
    ShowTheme,
    Ticket
)


class ShowThemeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShowTheme
        fields = ("id", "name")


class PlanetariumDomeSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlanetariumDome
        fields = ("id", "name", "rows", "seats_in_row", "capacity")


class AstronomyShowSerializer(serializers.ModelSerializer):
    class Meta:
        model = AstronomyShow
        fields = ("id", "title", "description", "show_themes")


class AstronomyShowImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = AstronomyShow
        fields = ("id", "image")


class AstronomyShowDetailSerializer(serializers.ModelSerializer):
    show_themes = ShowThemeSerializer(many=True, read_only=True)

    class Meta:
        model = AstronomyShow
        fields = ("id", "title", "description", "show_themes", "image")


class AstronomyShowListSerializer(AstronomyShowSerializer):
    show_themes = serializers.StringRelatedField(many=True, read_only=True)

    class Meta:
        model = AstronomyShow
        fields = ("id", "title", "description", "show_themes", "image")


class ShowSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShowSession
        fields = ("id", "show_time", "astronomy_show", "planetarium_dome")


class ShowSessionListSerializer(ShowSessionSerializer):
    astronomy_show_title = serializers.CharField(
        source="astronomy_show.title",
        read_only=True
    )
    astronomy_show_image = serializers.ImageField(
        source="astronomy_show.image",
        read_only=True
    )
    planetarium_dome_name = serializers.CharField(
        source="planetarium_dome.name",
        read_only=True
    )
    planetarium_dome_capacity = serializers.IntegerField(
        source="planetarium_dome.capacity",
        read_only=True
    )
    tickets_available = serializers.IntegerField(read_only=True)

    class Meta:
        model = ShowSession
        fields = (
            "id",
            "astronomy_show_title",
            "astronomy_show_image",
            "planetarium_dome_name",
            "planetarium_dome_capacity",
            "tickets_available",
            "show_time",
        )


class TicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = ("id", "row", "seat", "show_session")

    def validate(self, attrs):
        data = super().validate(attrs=attrs)
        Ticket.validate_show_session_show_time(
            attrs["show_session"],
            ValidationError,
        )
        Ticket.validate_ticket(
            attrs["row"],
            attrs["seat"],
            attrs["show_session"].planetarium_dome,
            ValidationError,
        )
        return data


class TicketSeatSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = ("row", "seat")


class TicketListSerializer(TicketSerializer):
    show_session = ShowSessionListSerializer(read_only=True)


class ReservationSerializer(serializers.ModelSerializer):  # POST
    tickets = TicketSerializer(many=True, allow_empty=False)

    class Meta:
        model = Reservation
        fields = ("id", "tickets", "created_at")

    def validate_tickets(self, attrs):
        seen_seats = set()
        for ticket_attrs in attrs:
            reserved_seat_key = (
                ticket_attrs["show_session"].id,
                ticket_attrs["row"],
                ticket_attrs["seat"],
            )
            if reserved_seat_key in seen_seats:
                raise serializers.ValidationError(
                    "some of the selected seats are already reserved."
                )
            seen_seats.add(reserved_seat_key)
        return attrs

    def create(self, validated_data):
        try:
            with transaction.atomic():
                tickets_data = validated_data.pop("tickets")
                reservation = Reservation.objects.create(**validated_data)
                tickets = [
                    Ticket(reservation=reservation, **ticket_data)
                    for ticket_data in tickets_data
                ]
                Ticket.objects.bulk_create(tickets)
                return reservation
        except IntegrityError:
            raise serializers.ValidationError(
                "some of the selected seats are already reserved."
            )


class ReservationListSerializer(ReservationSerializer):  # LIST
    tickets = TicketListSerializer(many=True, read_only=True)


class ShowSessionDetailSerializer(serializers.ModelSerializer):  # RETRIEVE
    astronomy_show = AstronomyShowListSerializer(read_only=True)
    planetarium_dome = PlanetariumDomeSerializer(read_only=True)
    reserved_seats = TicketSeatSerializer(
        many=True,
        read_only=True,
        source="tickets"
    )

    class Meta:
        model = ShowSession
        fields = (
            "id",
            "astronomy_show",
            "planetarium_dome",
            "reserved_seats",
            "show_time",
        )
