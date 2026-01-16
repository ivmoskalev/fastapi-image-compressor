# fastapi-image-compressor

High-performance image processing service built with FastAPI and Kafka. Processes images asynchronously with automatic format conversion, resizing, and compression.

## Features

- **Format Support**: JPG, PNG, GIF (including animated GIFs)
- **Automatic Conversion**: PNG → JPG with transparency handling
- **Smart Resizing**: Fits images within 640x640 while preserving aspect ratio
- **Gifsicle Integration**: Professional GIF optimization with lossy compression
- **Asynchronous Processing**: Kafka-based job queue with Redis state storage
- **Parallel Workers**: Multi-process worker pool for concurrent image processing
- **High Quality**: LANCZOS resampling with configurable JPEG quality (default: 85)
- **Progressive JPEG**: Optimized for web delivery
- **Decompression Bomb Protection**: MAX_PIXELS limit to prevent resource exhaustion

## Architecture

```
┌──────────┐        ┌─────────┐        ┌───────┐        ┌─────────┐
│  Client  │───────▶│   API   │───────▶│ Kafka │───────▶│ Workers │
└──────────┘        │FastAPI  │        │Queue  │        │11 procs │
     │              └─────────┘        └───────┘        └─────────┘
     │                   │                                    │
     │                   ▼                                    ▼
     │              ┌─────────┐                          ┌─────────┐
     └─────────────▶│  Redis  │◀─────────────────────────│ Storage │
                    │  State  │                          │ /data   │
                    └─────────┘                          └─────────┘
```

**Components:**
- **FastAPI API**: Handles uploads, returns job IDs, serves processed images
- **Kafka**: Message queue with 16 partitions for job distribution
- **Redis**: Job state tracking (queued, processing, done, failed)
- **Workers**: 11 processes consuming from Kafka partitions
- **Storage**: Docker volume for original and processed images

## Requirements

- Docker & Docker Compose
- Python 3.12+ (for local development)
- Gifsicle (pre-installed in Docker image; optional for local development)
- 2GB+ RAM recommended

## Quick Start

```bash
# Clone the repository
git clone https://github.com/ivmoskalev/fastapi-image-compressor.git
cd fastapi-image-compressor

# Start all services
docker compose up -d

# Wait for services to be ready (~15 seconds)
sleep 15

# Test with PNG → JPG conversion
JOB_ID=$(curl -s -F "file=@test_images/media_16ad2258cac6171d66942b13b8cd4839f0b6be6f3.png" \
  http://localhost:8000/images/process | python3 -c "import sys,json; print(json.load(sys.stdin)['job_id'])")
echo "Job ID: $JOB_ID"

# Wait for processing
sleep 2

# Check job status
curl -s http://localhost:8000/jobs/$JOB_ID | python3 -m json.tool

# Download processed image
curl -s http://localhost:8000/jobs/$JOB_ID/result -o processed_png.jpg
echo "Saved to processed_png.jpg"

# Test with large JPG compression
JOB_ID=$(curl -s -F "file=@test_images/The_motherland_hears.jpg" \
  http://localhost:8000/images/process | python3 -c "import sys,json; print(json.load(sys.stdin)['job_id'])")
sleep 2
curl -s http://localhost:8000/jobs/$JOB_ID/result -o processed_jpg.jpg
echo "Saved to processed_jpg.jpg"

# Test with animated GIF
JOB_ID=$(curl -s -F "file=@test_images/Lights_Out_Large_GIF.gif" \
  http://localhost:8000/images/process | python3 -c "import sys,json; print(json.load(sys.stdin)['job_id'])")
sleep 2
curl -s http://localhost:8000/jobs/$JOB_ID/result -o processed_gif.gif
echo "Saved to processed_gif.gif"

# View processing stats
ls -lh processed_*.{jpg,gif} test_images/
```

**Expected behavior:**
- PNG converted to JPG with transparency → white background
- Large JPG resized to fit 640x640 box
- Animated GIF preserved with all frames resized
- Processing time: 0.5-1.0s per image

## API Endpoints

### POST /images/process
Upload an image for processing.

**Request:**
```bash
curl -F "file=@image.jpg" http://localhost:8000/images/process
```

**Response:**
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

**Supported formats:** JPG, JPEG, PNG, GIF
**Max file size:** 10MB (configurable)

### GET /jobs/{job_id}
Get job status.

**Response:**
```json
{
  "status": "done",
  "output_path": "/data/processed/550e8400-e29b-41d4-a716-446655440000.jpg",
  "output_format": "jpeg",
  "created_at": 1768546420.123,
  "updated_at": 1768546421.456
}
```

**Status values:** `queued`, `processing`, `done`, `failed`

### GET /jobs/{job_id}/result
Download processed image.

**Response:** Binary image data (JPEG or GIF)

### GET /healthz
Liveness check.

### GET /readyz
Readiness check (includes Redis ping).

## Configuration

Environment variables (set in `docker-compose.yml`):

```yaml
KAFKA_BOOTSTRAP_SERVERS: kafka:9092
KAFKA_TOPIC: image.jobs
REDIS_URL: redis://redis:6379/0
DATA_DIR: /data
MAX_UPLOAD_MB: 10              # Max upload size in megabytes
MAX_PIXELS: 50000000           # Decompression bomb limit
JPEG_QUALITY: 85               # JPEG quality (1-100)
GIF_LOSSY: 30                  # Gifsicle lossy compression level (0-200, 30=balanced)
GIF_MAX_WIDTH: 640             # Max GIF width in pixels
GIF_MAX_HEIGHT: 640            # Max GIF height in pixels
JOB_TTL_SECONDS: 3600          # Redis job TTL
```

## Development

### Local Setup

```bash
# Install uv package manager
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install dependencies
uv sync

# Optional: Install gifsicle for full test coverage
# Ubuntu/Debian:
sudo apt-get install gifsicle
# macOS:
brew install gifsicle

# Run tests
uv run pytest

# Run linting
uv run ruff check src/
uv run mypy src/

# Format code
uv run ruff format src/
```

### Project Structure

```
fastapi-image-compressor/
├── src/
│   └── image_service/
│       ├── api.py           # FastAPI application
│       ├── config.py        # Settings and configuration
│       ├── gifsicle.py      # Gifsicle CLI wrapper
│       ├── image_ops.py     # Image processing logic
│       ├── models.py        # Pydantic models
│       ├── storage.py       # Redis operations
│       └── worker/
│           └── main.py      # Kafka consumer workers
├── tests/
│   ├── test_config.py       # Configuration tests
│   ├── test_gifsicle.py     # Gifsicle integration tests
│   └── test_image_ops.py    # Image processing tests
├── scripts/
│   └── stress_test.py       # Load testing script
├── Dockerfile               # Container image
├── docker-compose.yml       # Service orchestration
└── pyproject.toml          # Python dependencies
```

## Testing

### Unit Tests
```bash
uv run pytest
```

### Stress Test
```bash
# Ensure services are running
docker compose up -d

# Run stress test (12 parallel requests)
uv run python scripts/stress_test.py
```

**Expected output:**
```
Results:
  Successes: 12/12
  Failures:  0/12

Latency (successful requests):
  Min: 0.51s
  Max: 0.97s
  Avg: 0.82s
```

## Image Processing Details

### Conversion Rules

| Input Format | Output Format | Processing |
|-------------|---------------|------------|
| PNG         | JPG           | Convert with white background for transparency |
| JPG         | JPG           | Resize and recompress with PIL |
| GIF (static)| JPG           | Convert to static JPEG |
| GIF (animated)| GIF         | Resize and optimize with Gifsicle (lossy compression + frame optimization) |

### GIF Processing with Gifsicle

Animated GIFs are processed using [Gifsicle](https://www.lcdf.org/gifsicle/), a professional GIF optimizer:

- **Lossy Compression**: Reduces file size by 40-60% with minimal quality loss (configurable via `GIF_LOSSY`)
- **Frame Optimization**: Removes duplicate pixels between frames
- **Palette Reduction**: Optimizes color palettes
- **Resize Preservation**: Maintains animation smoothness during resize operations
- **Better than PIL**: Produces smaller files with better quality compared to PIL-only processing

### Resize Behavior

Images are resized to fit within a 640x640 box while preserving aspect ratio:

```
2000x1500 → 640x480   (landscape)
1500x2000 → 480x640   (portrait)
2000x2000 → 640x640   (square)
800x600   → 640x480   (small, still resized)
```

### Compression Results

Typical compression ratios:
- **Large JPG (2000x1500, 3.4MB)** → 640x480, 106KB (96.9% reduction)
- **Portrait JPG (1500x2000, 1.7MB)** → 480x640, 50KB (97.1% reduction)
- **PNG (4KB)** → JPG 2.3KB (42% reduction)

## Accessing Processed Images

### Method 1: Via API (Recommended)
```bash
# Upload
JOB_ID=$(curl -s -F "file=@image.jpg" http://localhost:8000/images/process | \
  python3 -c "import sys,json; print(json.load(sys.stdin)['job_id'])")

# Download
curl "http://localhost:8000/jobs/$JOB_ID/result" -o result.jpg
```

### Method 2: Copy from Container
```bash
docker compose cp worker:/data/processed/. ./processed_images/
docker compose cp worker:/data/original/. ./original_images/
```

### Method 3: Direct Volume Access
```bash
# Find volume location
docker volume inspect fastapi-image-compressor_image-data --format '{{.Mountpoint}}'

# Access (requires root)
sudo ls /var/lib/docker/volumes/fastapi-image-compressor_image-data/_data/processed/
```

## Troubleshooting

### Services Won't Start

```bash
# Check service status
docker compose ps

# View logs
docker compose logs kafka
docker compose logs worker
docker compose logs api
```

### Kafka Issues

```bash
# Check Kafka topics
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server kafka:9092 --list

# Check consumer groups
docker compose exec kafka /opt/kafka/bin/kafka-consumer-groups.sh \
  --bootstrap-server kafka:9092 --list
```

### Worker Not Processing Jobs

```bash
# Check worker logs
docker compose logs worker -f

# Verify workers are assigned partitions
docker compose logs worker | grep "assigned partitions"
```

### Redis Connection Issues

```bash
# Test Redis connectivity
docker compose exec api redis-cli -h redis ping
```
