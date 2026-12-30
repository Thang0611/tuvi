FROM python:3.14.7-slim@sha256:51dafde81dbdb6ebde285137a295cf18a47ca95234fe388a343719cb97305b3d
# 999 is the owner of the archives. New volumes take the owner of these directories.
RUN install -d -o 999 -g 999 -m 0700 /state /backup
COPY ops/backup/offsite.py /opt/tuvi/offsite.py
USER 999:999
ENTRYPOINT ["python", "-I", "/opt/tuvi/offsite.py"]
CMD ["loop"]
