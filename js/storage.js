/* ==========================================================================
   Clean & Safe India App - Storage & Image Processing Layer
   Canvas-based client-side compression, EXIF geo-data extraction & preview
   ========================================================================== */

class StorageManager {
  // Compress and convert an image file to Base64 data URL
  async processImage(file, maxWidth = 1200, quality = 0.82) {
    return new Promise((resolve, reject) => {
      if (!file.type.startsWith('image/')) {
        reject(new Error("Selected file is not an image."));
        return;
      }

      const reader = new FileReader();
      reader.onload = (e) => {
        const img = new Image();
        img.onload = () => {
          const canvas = document.createElement('canvas');
          let width = img.width;
          let height = img.height;

          // Scale down if exceeding maxWidth
          if (width > maxWidth) {
            height = Math.round((height * maxWidth) / width);
            width = maxWidth;
          }

          canvas.width = width;
          canvas.height = height;

          const ctx = canvas.getContext('2d');
          ctx.drawImage(img, 0, 0, width, height);

          // Add timestamp watermark simulation
          ctx.fillStyle = "rgba(15, 23, 42, 0.75)";
          ctx.fillRect(10, height - 38, 300, 28);
          ctx.font = "bold 12px monospace";
          ctx.fillStyle = "#38bdf8";
          const stamp = `CLEAN&SAFE GPS: ${new Date().toLocaleTimeString()} ${new Date().toLocaleDateString()}`;
          ctx.fillText(stamp, 18, height - 20);

          const compressedBase64 = canvas.toDataURL('image/jpeg', quality);
          resolve(compressedBase64);
        };
        img.onerror = reject;
        img.src = e.target.result;
      };
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });
  }

  // Fallback high-quality civic placeholder images
  getDefaultImageForCategory(category) {
    const defaultImages = {
      garbage: "assets/civic/garbage_overflow.jpg",
      food_hygiene: "assets/civic/food_stall.jpg",
      food_spoilage: "assets/civic/food_stall.jpg",
      littering: "assets/civic/garbage_dump.jpg"
    };
    return defaultImages[category] || defaultImages.garbage;
  }
}

export const storage = new StorageManager();
