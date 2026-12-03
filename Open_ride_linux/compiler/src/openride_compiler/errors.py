"""Erreurs du compilateur et codes de retour de la ligne de commande (lot B1 §3.3)."""

from __future__ import annotations

EXIT_OK = 0
EXIT_INPUT = 1      # GPX invalide ou trop court, sortie existante sans --force, .world invalide
EXIT_INTERNAL = 2
EXIT_NETWORK = 3     # route-precheck, route-prefetch : aucune route refusée, au moins une en RÉSEAU (lot NR2)


class CompileError(Exception):
    """Erreur d'entrée : le GPX ne peut pas donner de parcours (code de retour 1)."""


class NetworkError(CompileError):
    """Serveur injoignable ou en panne après toutes les reprises (lot NR2) : pas une faute de la recette.

    Sous-classe de `CompileError` : les commandes existantes s'arrêtent comme avant ; le pré-contrôle et le
    préchargement en font l'état RÉSEAU, rejoué plus tard au lieu d'être compté comme un refus.
    """


class CacheMissError(CompileError):
    """Donnée absente du cache alors que le réseau est interdit (`--offline`, lot NR2) : état ENVIRONNEMENT."""
