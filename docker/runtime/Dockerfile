# Linux/amd64. Supply three locally audited images, never a floating default.
# The operator checks each config digest BEFORE invoking the offline builder.
ARG QB_BASE_IMAGE
ARG QB_CLI_IMAGE
ARG QB_RELAY_IMAGE
FROM ${QB_CLI_IMAGE} AS cli
FROM ${QB_RELAY_IMAGE} AS relay
FROM ${QB_BASE_IMAGE}
USER root
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 \
    OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 \
    PI_SKIP_VERSION_CHECK=1 PI_OFFLINE=1
# BuildKit mounts only the locked wheelhouse during this step. Keep the base
# interpreter untouched and inherit its already pinned numerical dependencies.
RUN --mount=type=bind,source=docker/runtime/wheelhouse,target=/wheelhouse,ro \
    python -I -m venv --without-pip --system-site-packages /opt/qb-env && \
    python -I -m pip --isolated --python /opt/qb-env/bin/python --disable-pip-version-check \
      install --no-index --no-cache-dir --no-deps --require-hashes --only-binary=:all: \
      --no-compile -r /wheelhouse/requirements.txt
ENV PATH="/opt/qb-env/bin:${PATH}"
RUN python -I -c 'import sys,pyarrow,osqp,yaml,jinja2,markupsafe,setuptools,joblib,cloudpickle; from importlib.metadata import version; assert sys.prefix=="/opt/qb-env" and all(version(k)==v for k,v in {"pyarrow":"26.0.1","osqp":"1.1.3","PyYAML":"6.0.4","Jinja2":"3.1.6","MarkupSafe":"3.0.4","setuptools":"84.2.1","joblib":"1.6.0","cloudpickle":"3.1.3"}.items())'
# Only the approved Node binary, license, Pi closure and its lock. No home,
# credentials, npm cache, other agents, data or upstream proxy in this image.
COPY --from=cli /opt/qb-cli/node/bin/node /usr/local/bin/node
COPY --from=cli /opt/qb-cli/node/LICENSE /opt/qb-cli/node/LICENSE
COPY --from=cli /opt/qb-cli/pi/package-lock.json /opt/qb-cli/pi/package-lock.json
COPY --from=cli /opt/qb-cli/pi/node_modules/ /opt/qb-cli/pi/node_modules/
# Keep the socket relay's extra shared objects off Python's loader path.
COPY --from=relay /usr/bin/socat /opt/qb-relay/socat
COPY --from=relay /usr/lib/x86_64-linux-gnu/libwrap.so.0 /usr/lib/x86_64-linux-gnu/libnsl.so.2 \
    /usr/lib/x86_64-linux-gnu/libtirpc.so.3 /usr/lib/x86_64-linux-gnu/libgssapi_krb5.so.2 \
    /usr/lib/x86_64-linux-gnu/libkrb5.so.3 /usr/lib/x86_64-linux-gnu/libk5crypto.so.3 \
    /usr/lib/x86_64-linux-gnu/libcom_err.so.2 /usr/lib/x86_64-linux-gnu/libkrb5support.so.0 \
    /usr/lib/x86_64-linux-gnu/libkeyutils.so.1 /opt/qb-relay/lib/
RUN set -eu; test "$(uname -m)" = x86_64; \
    test "$(node --version)" = v22.24.0; \
    node -e 'const p = require("/opt/qb-cli/pi/node_modules/@earendil-works/pi-coding-agent/package.json"); if (p.name !== "@earendil-works/pi-coding-agent" || p.version !== "1.10.0" || p.license !== "MIT") process.exit(1)'; \
    chmod -R a+rX,a-w /opt/qb-cli /opt/qb-relay; \
    printf '%s\n' '#!/bin/sh' 'LD_LIBRARY_PATH=/opt/qb-relay/lib exec /opt/qb-relay/socat "$@"' > /usr/local/bin/socat; \
    chmod 0555 /usr/local/bin/socat /usr/local/bin/node; socat -V; \
    groupadd -g 10001 agent; useradd -m -s /bin/bash -u 10001 -g 10001 agent; \
    install -d -o 10001 -g 10001 -m 0755 /work /logs/agent /logs/artifacts /tmp/harbor-pi-agent; \
    test "$(/opt/qb-cli/pi/node_modules/.bin/pi --version)" = 1.10.0; \
    python -I -c 'import sys,numpy,scipy,pandas,sklearn,lightgbm; assert sys.version_info[:3]==(3,12,10) and (numpy.__version__,scipy.__version__,pandas.__version__,sklearn.__version__,lightgbm.__version__)==("2.2.6","1.15.3","2.3.3","1.10.0","4.7.0")'
COPY src/quantreforge/__init__.py src/quantreforge/fx.py src/quantreforge/prepare.py src/quantreforge/check_submission.py /usr/local/lib/python3.12/site-packages/quantreforge/
RUN python -I -m quantreforge.prepare --help >/dev/null && \
    python -I -m quantreforge.check_submission --help >/dev/null
# Harbor performs setup and file transfers as root. The task must explicitly
# select UID 10001 for Pi, so Harbor also chowns the generated provider files.
WORKDIR /work
