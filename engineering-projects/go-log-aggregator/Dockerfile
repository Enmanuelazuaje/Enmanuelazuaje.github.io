# syntax=docker/dockerfile:1
# Multi-stage build: compile with the full Go toolchain, ship only a static binary.
# Final image is ~7 MB, has no shell or package manager, and runs as a non-root user.

FROM golang:1.22-alpine AS build
WORKDIR /src
COPY go.mod ./
RUN go mod download
COPY *.go ./
RUN go test ./... \
 && CGO_ENABLED=0 GOOS=linux go build -trimpath -ldflags="-s -w" -o /out/log-aggregator .

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/log-aggregator /usr/local/bin/log-aggregator
COPY data/access.log /data/access.log
USER nonroot:nonroot
ENTRYPOINT ["/usr/local/bin/log-aggregator"]
CMD ["-file", "/data/access.log"]
