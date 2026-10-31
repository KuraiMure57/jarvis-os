    while True:
        payload = {
            "timeout": TELEGRAM_POLL_TIMEOUT,
            "allowed_updates": [
                "message",
                "callback_query",
            ],
        }

        if offset is not None:
            payload["offset"] = offset

        try:
            result = telegram_api_call(
                "getUpdates",
                payload,
            )

            if not result.get(
                "ok",
                False,
            ):
                print(
                    "[Kurara OS] Telegram devolvió "
                    "una respuesta no válida."
                )

                time.sleep(3)

                continue

            updates = result.get(
                "result",
                [],
            )

            for update in updates:
                offset = (
                    int(
                        update.get(
                            "update_id",
                            0,
                        )
                    )
                    + 1
                )

                message = update.get(
                    "message"
                )

                callback_query = update.get(
                    "callback_query"
                )

                if message:
                    process_telegram_message(
                        message
                    )

                if callback_query:
                    process_telegram_callback(
                        callback_query
                    )

            # IMPORTANTE: la comprobación se realiza DESPUÉS de
            # procesar todas las actualizaciones recibidas. Si el
            # usuario ha enviado /exit antes del relevo, ese comando
            # ejecutará sys.exit(0) y jamás llegará a este punto.
            if should_trigger_handoff(
                start_timestamp
            ):
                perform_automatic_handoff(
                    TELEGRAM_CHAT_ID
                )

            # Evita un ciclo rápido de peticiones si getUpdates devuelve vacío.
            time.sleep(3)

        except KeyboardInterrupt:
            print(
                "[Kurara OS] Bot detenido."
            )

            break

        except Exception as error:
            print(
                "[Kurara OS] Error en polling "
                "de Telegram:",
                error,
            )

            time.sleep(5)


# ============================================================
# CLI
# ============================================================

def main():
    # Timestamp único de esta instancia. El reloj del autorelevo
    # empieza exactamente cuando arranca main().
    start_timestamp = time.time()

    # Kurara OS funciona como servicio persistente: no necesita
    # argumentos de consola y arranca directamente el polling.
    if not TELEGRAM_BOT_TOKEN:
        raise RuntimeError(
            "Falta TELEGRAM_BOT_TOKEN. Kurara OS no puede iniciar Telegram."
        )

    run_telegram_bot(
        start_timestamp
    )


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    try:
        main()

    except KeyboardInterrupt:
        print(
            "\n[Kurara OS] Proceso detenido."
