# One image for many challenges: the CHALLENGE variable selects the one to start.
FROM python:3.12-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev
COPY src /src
# The pwn programs are built without the usual protections, on purpose.
RUN cd /src/pwn && for f in *.c; do \
      gcc -O0 -w -fno-stack-protector -fcf-protection=none -no-pie -o "${f%.c}" "$f" || exit 1; \
    done \
 && cd /src/reverse && gcc -O1 -w -o strings strings.c && gcc -O1 -w -o xor xor.c \
 && gcc -O1 -w -s -o vm vm.c && rm *.c

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py ./
COPY --from=build /src/pwn pwn
COPY --from=build /src/reverse reverse
USER 10001
EXPOSE 8080
CMD ["python", "main.py"]
