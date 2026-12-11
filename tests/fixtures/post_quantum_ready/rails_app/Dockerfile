# syntax=docker/dockerfile:1
ARG BASE_IMAGE=ruby:4.0.10-slim-trixie
FROM ${BASE_IMAGE} AS base
RUN apt-get update

FROM openresty/openresty:1.27.1.2-bookworm AS openresty

FROM base AS production
COPY --from=openresty /usr/local/openresty /usr/local/openresty
