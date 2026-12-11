FROM postgres:16-alpine AS construir
RUN apk add --no-cache build-base git
RUN git clone --depth 1 --branch v1.0.0 https://github.com/pgvector/pgvector.git /fonte \
    && make -C /fonte OPTFLAGS="" with_llvm=no \
    && make -C /fonte OPTFLAGS="" with_llvm=no DESTDIR=/extensao install

FROM postgres:16-alpine
COPY --from=construir /extensao/usr/local/ /usr/local/
