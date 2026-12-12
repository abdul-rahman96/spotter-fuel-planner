from django.db import models


class StationSnapshot(models.Model):
    id = models.CharField(primary_key=True, max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    source_rows = models.PositiveIntegerField()
    domestic_station_count = models.PositiveIntegerField()
    confirmed_station_count = models.PositiveIntegerField()


class ActiveCatalog(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1)
    snapshot = models.ForeignKey(StationSnapshot, on_delete=models.PROTECT)


class CatalogStation(models.Model):
    snapshot = models.ForeignKey(StationSnapshot, on_delete=models.CASCADE)
    station_id = models.CharField(max_length=32)
    name = models.CharField(max_length=160)
    latitude = models.FloatField()
    longitude = models.FloatField()
    price = models.DecimalField(max_digits=14, decimal_places=8)
    source = models.CharField(max_length=512)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["snapshot", "station_id"], name="unique_station_per_snapshot"),
        ]
        indexes = [models.Index(fields=["snapshot", "latitude"], name="station_latitude_index")]
