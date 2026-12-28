FROM golang:1.27.5 AS build
WORKDIR /src
# Separate step, so that a code change does not download the packages again.
COPY go.mod go.sum ./
RUN go mod download
COPY . .
# Without CGO, the program needs no system libraries and can run in an empty image.
RUN CGO_ENABLED=0 go build -o /api .
RUN mkdir /data

FROM scratch
COPY --from=build /api /api
# A new volume takes its owner from this folder.
COPY --from=build --chown=1000:1000 /data /data
# The workers must use the same user, because both write to the shared storage.
USER 1000:1000
ENTRYPOINT ["/api"]
