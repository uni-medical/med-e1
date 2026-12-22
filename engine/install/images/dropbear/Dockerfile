# dropbearmulti, statically linked: the sshd the engine's layer puts into every service image (runtime/layer),
# whatever the image is made of. install.sh builds this once and copies /dropbearmulti out of it.
FROM alpine:3.20 AS build
RUN apk add --no-cache build-base linux-headers curl
ARG VERSION=2024.86
RUN curl -fsSL --retry 5 https://github.com/mkj/dropbear/archive/refs/tags/DROPBEAR_${VERSION}.tar.gz | tar xz \
 && cd dropbear-DROPBEAR_${VERSION} \
 && ./configure --disable-zlib --disable-pam --disable-lastlog --disable-utmp --disable-utmpx --disable-wtmp \
      --disable-wtmpx --enable-static \
 && make -j"$(nproc)" PROGRAMS="dropbear dbclient dropbearkey" MULTI=1 STATIC=1 \
 && strip dropbearmulti && cp dropbearmulti /dropbearmulti
FROM scratch
COPY --from=build /dropbearmulti /dropbearmulti
