from datetime import datetime

from django.db.models import Count, F
from drf_spectacular.utils import extend_schema, OpenApiParameter
from drf_spectacular.types import OpenApiTypes
from rest_framework import mixins, status, serializers
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import (
    GenericViewSet,
    ModelViewSet,
    ReadOnlyModelViewSet,
)

from planetarium.models import (
    AstronomyShow,
    PlanetariumDome,
    Reservation,
    ShowSession,
    ShowTheme,
)
from planetarium.pagination import (
    ReservationPagination,
    ShowSessionPagination,
)
from planetarium.permissions import IsAdminOrIfAuthenticatedReadOnly
from planetarium.serializers import (
    AstronomyShowDetailSerializer,
    AstronomyShowImageSerializer,
    AstronomyShowListSerializer,
    AstronomyShowSerializer,
    PlanetariumDomeSerializer,
    ReservationListSerializer,
    ReservationSerializer,
    ShowSessionDetailSerializer,
    ShowSessionListSerializer,
    ShowSessionSerializer,
    ShowThemeSerializer,
)


class ShowThemeViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    GenericViewSet,
):
    queryset = ShowTheme.objects.all()
    serializer_class = ShowThemeSerializer
    permission_classes = (IsAdminOrIfAuthenticatedReadOnly,)


class PlanetariumDomeViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    GenericViewSet,
):
    queryset = PlanetariumDome.objects.all()
    serializer_class = PlanetariumDomeSerializer
    permission_classes = (IsAdminOrIfAuthenticatedReadOnly,)


class AstronomyShowViewSet(
    mixins.CreateModelMixin,
    ReadOnlyModelViewSet,
):
    queryset = AstronomyShow.objects.all()
    serializer_class = AstronomyShowSerializer
    permission_classes = (IsAdminOrIfAuthenticatedReadOnly,)

    @staticmethod
    def _params_to_ints(qs):
        """Converts a list of string IDs to a list of integers"""

        return [
            int(str_id) for str_id in qs.split(",")
        ]

    @action(
        methods=["POST"],
        detail=True,
        url_path="upload-image",
    )
    def upload_image(self, request, pk=None):
        obj = self.get_object()
        serializer = self.get_serializer(obj, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        parameters=[
            OpenApiParameter(
                "title",
                type=OpenApiTypes.STR,
                description=(
                    "Filter by astronomy show title "
                    "(ex. ?title=mercury)"
                ),
                required=False,
            ),
            OpenApiParameter(
                "show_themes",
                type=OpenApiTypes.STR,
                description="Filter by show themes IDs (ex. ?show_themes=1,2)",
                required=False,
            ),
        ]
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def get_serializer_class(self):
        if self.action == "list":
            return AstronomyShowListSerializer

        if self.action == "retrieve":
            return AstronomyShowDetailSerializer

        if self.action == "upload_image":
            return AstronomyShowImageSerializer

        return AstronomyShowSerializer

    def get_queryset(self):
        """Retrieve the astronomy shows with filters"""

        queryset = (
            super().get_queryset()
            .prefetch_related("show_themes")
        )

        title = self.request.query_params.get("title")
        themes = (
            self.request.query_params.get("show_themes")
            or self.request.query_params.get("themes")
        )

        if title:
            queryset = queryset.filter(title__icontains=title)

        if themes:
            try:
                queryset = queryset.filter(
                    show_themes__id__in=self._params_to_ints(themes)
                )
            except ValueError:
                raise serializers.ValidationError(
                    {
                        "show_themes": (
                            "show_themes must be list[int]"
                            " (ex. ?show_themes=1,2)"
                        )
                    }
                )

        return queryset.distinct()


class ShowSessionViewSet(ModelViewSet):
    queryset = ShowSession.objects.select_related(
        "astronomy_show",
        "planetarium_dome"
    ).annotate(
        tickets_available=(
            F("planetarium_dome__rows")
            * F("planetarium_dome__seats_in_row")
            - Count("tickets")
        )
    )
    serializer_class = ShowSessionSerializer
    pagination_class = ShowSessionPagination
    permission_classes = (IsAdminOrIfAuthenticatedReadOnly,)

    def get_queryset(self):
        queryset = super().get_queryset()

        date = self.request.query_params.get("date")
        astronomy_show = (
            self.request.query_params.get("astronomy_show")
            or self.request.query_params.get("show")
        )

        if date:
            try:
                date = datetime.strptime(date, "%Y-%m-%d").date()
                queryset = queryset.filter(show_time__date=date)
            except ValueError:
                raise serializers.ValidationError(
                    {
                        "date": (
                            "date must be '%Y-%m-%d'"
                            " (ex. ?date=2024-10-21)"
                        )
                    }
                )

        if astronomy_show:
            try:
                queryset = queryset.filter(
                    astronomy_show_id=int(astronomy_show))
            except ValueError:
                raise serializers.ValidationError(
                    {
                        "astronomy_show": (
                            "astronomy_show must be int"
                            " (ex. ?astronomy_show=1)"
                        )
                    }
                )

        if self.action == "retrieve":
            queryset = queryset.prefetch_related(
                "astronomy_show__show_themes",
                "tickets",
            )

        return queryset.distinct()

    def get_serializer_class(self):
        if self.action == "list":
            return ShowSessionListSerializer

        if self.action == "retrieve":
            return ShowSessionDetailSerializer

        return ShowSessionSerializer

    @extend_schema(
        parameters=[
            OpenApiParameter(
                "astronomy_show",
                type=OpenApiTypes.INT,
                description=(
                    "Filter by astronomy show ID "
                    "(ex. ?astronomy_show=1)"
                ),
                required=False,
            ),
            OpenApiParameter(
                "date",
                type=OpenApiTypes.DATE,
                description="Filter by show date (ex. ?date=2026-06-26)",
                required=False,
            ),
        ]
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)


class ReservationViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    GenericViewSet,
):
    queryset = (
        Reservation.objects.prefetch_related(
            "tickets__show_session__astronomy_show",
            "tickets__show_session__planetarium_dome"
        )
    )
    serializer_class = ReservationSerializer
    pagination_class = ReservationPagination
    permission_classes = (IsAuthenticated,)

    def get_serializer_class(self):
        if self.action == "list":
            return ReservationListSerializer

        return ReservationSerializer

    def get_queryset(self):
        return (
            super().get_queryset()
            .filter(user=self.request.user)
        )

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
