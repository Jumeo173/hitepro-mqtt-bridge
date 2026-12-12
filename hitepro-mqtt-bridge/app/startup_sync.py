"""Синхронизация состояний при старте моста через контрол Reload.

HitePro не ретранслирует статусы при подключении клиента, но умеет
перезапубликовать все данные по команде Reload. Схема: через 1 с после
коннекта публикуем Reload=1 (к этому моменту подписки уже активны),
пачка значений заполняет STATE, через 5 с после коннекта раздаём
начальные состояния уже с правдой с сервера.

threading.Timer, а не asyncio: вызывается из коллбеков paho,
где гарантий по event loop нет.
"""
import logging
import threading

_LOGGER = logging.getLogger(__name__)

RELOAD_TOPIC = "/devices/hite-pro/controls/Reload/on"
RELOAD_DELAY_SEC = 1.0     # пауза перед Reload: подписки должны успеть встать
STATES_DELAY_SEC = 5.0     # пауза перед раздачей: пачка должна успеть дойти


class StartupSync:
    def __init__(self, initial_states_cb):
        self._cb = initial_states_cb
        self._reload_timer = None
        self._states_timer = None

    def kick(self, client):
        """Вызывать из on_connect при каждом подключении."""
        self.cancel()
        self._reload_timer = threading.Timer(RELOAD_DELAY_SEC, self._reload,
                                             args=(client,))
        self._reload_timer.daemon = True
        self._reload_timer.start()
        self._states_timer = threading.Timer(STATES_DELAY_SEC, self._states,
                                             args=(client,))
        self._states_timer.daemon = True
        self._states_timer.start()
        _LOGGER.info("Reload-синхронизация запланирована: пинок через %.0f с, "
                     "initial_states через %.0f с",
                     RELOAD_DELAY_SEC, STATES_DELAY_SEC)

    def _reload(self, client):
        try:
            client.publish(RELOAD_TOPIC, "1", qos=0, retain=False)
            _LOGGER.info("Reload отправлен в HitePro")
        except Exception:
            _LOGGER.exception("Не удалось опубликовать Reload")

    def _states(self, client):
        try:
            self._cb(client)
            _LOGGER.info("Начальные состояния опубликованы после Reload-синхронизации")
        except Exception:
            _LOGGER.exception("Раздача начальных состояний после Reload упала")

    def cancel(self):
        for t in (self._reload_timer, self._states_timer):
            if t is not None:
                t.cancel()
        self._reload_timer = None
        self._states_timer = None
