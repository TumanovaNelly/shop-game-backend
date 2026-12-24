from django.db import models


class GameSession(models.Model):
    session_key = models.CharField(max_length=64, unique=True, db_index=True)
    state = models.JSONField()
    period = models.IntegerField(default=0)
    manages = models.JSONField(default=list)
    states = models.JSONField(default=list)
    rng_state = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)