FROM ghcr.io/ethos6/free-flight-api:1.0.0@sha256:3f1937f00c9a93e876b944ae2cc765f9a548d52faa9589467255ffd3ce5bad84

USER root

COPY --chown=app:app api.py config.py core.py predictor.py /tmp/ff_patch/
COPY --chown=app:app providers_init.py providers_readsb.py /tmp/ff_patch/

RUN set -eu; \
    TARGETS="/app/freeflight"; \
    SITE_PKG="$(python -c "import pathlib, site; print(' '.join(str(pathlib.Path(p)/'freeflight') for p in site.getsitepackages() if (pathlib.Path(p)/'freeflight').is_dir()))")"; \
    for dir in $TARGETS $SITE_PKG; do \
        if [ -d "$dir" ]; then \
            cp /tmp/ff_patch/api.py "$dir/api.py"; \
            cp /tmp/ff_patch/config.py "$dir/config.py"; \
            cp /tmp/ff_patch/core.py "$dir/core.py"; \
            cp /tmp/ff_patch/predictor.py "$dir/predictor.py"; \
            cp /tmp/ff_patch/providers_init.py "$dir/providers/__init__.py"; \
            cp /tmp/ff_patch/providers_readsb.py "$dir/providers/readsb.py"; \
            chown app:app "$dir/api.py" "$dir/config.py" "$dir/core.py" "$dir/predictor.py" "$dir/providers/__init__.py" "$dir/providers/readsb.py"; \
        fi; \
    done; \
    rm -rf /tmp/ff_patch; \
    python -m compileall -q /app/freeflight; \
    python -c "from freeflight.api import app; from freeflight.core import FreeFlight; from freeflight.predictor import KinematicPredictor; ff = FreeFlight(); assert set(ff.providers) >= {'adsb.fi', 'flyitalyadsb', 'adsb.lol', 'avioadsb', 'airplanes.live'}, ff.providers; assert ff.settings.predict_enabled is True; assert any(getattr(r, 'path', '') == '/v2/stream/{lat}/{lon}/{radius}' for r in app.routes)"

USER app

STOPSIGNAL SIGTERM

CMD ["sh", "-c", "exec uvicorn freeflight.api:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
