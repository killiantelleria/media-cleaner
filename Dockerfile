# slim (not alpine): it ships time zone data, so the schedule runs in your local time
FROM python:3.13.18-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg mkvtoolnix && rm -rf /var/lib/apt/lists/*   # join multi-part films, set the default audio track
COPY app /app
USER 99:100
EXPOSE 8787
CMD ["python", "/app/app.py"]
