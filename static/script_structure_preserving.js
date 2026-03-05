/**
 * GSTR-3B Structure-Preserving Extractor - Frontend JavaScript
 * Handles file uploads, job tracking, and progress monitoring
 */

const POLL_INTERVAL = 1000; // ms
const UPLOADER_CONFIG = {
  "gstr3b-structure": {
    endpoint: "/upload/gstr3b-structure",
    dropZoneId: "dropZone-gstr3b-structure",
    fileInputId: "fileInput-gstr3b-structure",
    folderInputId: "folderInput-gstr3b-structure",
    uploadBtnId: "uploadBtn-gstr3b-structure",
    selectedInfoId: "selectedInfo-gstr3b-structure",
    jobStatusId: "jobStatus-gstr3b-structure",
    progressWrapId: "progressWrap-gstr3b-structure",
    progressBarId: "progressBar-gstr3b-structure",
  },
};

let selectedFiles = {};
let currentJobId = null;

// ============================================================================
// UI Helpers
// ============================================================================

function showAlert(message, type = "danger") {
  const alertDiv = document.getElementById("globalAlert");
  alertDiv.className = `alert alert-${type} alert-dismissible fade show`;
  alertDiv.innerHTML = `
    ${message}
    <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
  `;
  alertDiv.classList.remove("d-none");
  setTimeout(() => alertDiv.classList.add("d-none"), 5000);
}

function updateSelectedInfo(uploaderId, files) {
  const config = UPLOADER_CONFIG[uploaderId];
  const infoDiv = document.getElementById(config.selectedInfoId);
  if (files && files.length > 0) {
    const size = Array.from(files).reduce((sum, f) => sum + f.size, 0);
    const sizeMB = (size / 1024 / 1024).toFixed(2);
    infoDiv.textContent = `${files.length} file(s) selected (${sizeMB} MB)`;
    document.getElementById(config.uploadBtnId).disabled = false;
  } else {
    infoDiv.textContent = "No files selected.";
    document.getElementById(config.uploadBtnId).disabled = true;
  }
}

function updateJobStatus(uploaderId, status, progress, message) {
  const config = UPLOADER_CONFIG[uploaderId];
  const statusDiv = document.getElementById(config.jobStatusId);
  const progressWrap = document.getElementById(config.progressWrapId);
  const progressBar = document.getElementById(config.progressBarId);

  statusDiv.textContent = `[${status}] ${message}`;

  if (progress > 0) {
    progressBar.style.width = `${progress}%`;
    progressBar.textContent = `${progress}%`;
    progressWrap.classList.remove("d-none");
  }

  if (status === "completed") {
    progressBar.className = "progress-bar bg-success";
  } else if (status === "failed") {
    progressBar.className = "progress-bar bg-danger";
  }
}

function populateSummaryTable(summary) {
  const tbody = document.querySelector("#summaryTable tbody");
  
  if (!summary || summary.length === 0) {
    tbody.innerHTML = '<tr><td colspan="6" class="text-center text-muted py-4">No uploads processed yet.</td></tr>';
    return;
  }

  tbody.innerHTML = summary.map(item => `
    <tr>
      <td class="text-truncate" title="${item.file_name}">${item.file_name}</td>
      <td><span class="badge text-bg-info">${item.gst_type}</span></td>
      <td>${item.month}</td>
      <td>${item.sections_extracted || item.rows_extracted || 0}</td>
      <td>
        <span class="badge ${item.status === 'Success' ? 'text-bg-success' : 'text-bg-danger'}">
          ${item.status}
        </span>
      </td>
      <td class="text-truncate small" title="${item.message}">${item.message}</td>
    </tr>
  `).join("");
}

function showDownloadLinks(downloads) {
  const downloadSection = document.getElementById("downloadSection");
  const downloadLinks = document.getElementById("downloadLinks");

  if (downloads && Object.keys(downloads).length > 0) {
    downloadLinks.innerHTML = Object.entries(downloads).map(([key, url]) => `
      <a href="${url}" class="btn btn-sm btn-primary me-2">
        📥 Download ${key.toUpperCase()}
      </a>
    `).join("");
    downloadSection.classList.remove("d-none");
  }
}

// ============================================================================
// File Handling
// ============================================================================

function setupUploader(uploaderId) {
  const config = UPLOADER_CONFIG[uploaderId];

  // Drop zone
  const dropZone = document.getElementById(config.dropZoneId);
  ["dragenter", "dragover", "dragleave", "drop"].forEach(eventName => {
    dropZone.addEventListener(eventName, preventDefaults, false);
  });

  function preventDefaults(e) {
    e.preventDefault();
    e.stopPropagation();
  }

  ["dragenter", "dragover"].forEach(eventName => {
    dropZone.addEventListener(eventName, highlight, false);
  });

  ["dragleave", "drop"].forEach(eventName => {
    dropZone.addEventListener(eventName, unhighlight, false);
  });

  function highlight(e) {
    dropZone.classList.add("highlight");
  }

  function unhighlight(e) {
    dropZone.classList.remove("highlight");
  }

  dropZone.addEventListener("drop", handleDrop, false);

  function handleDrop(e) {
    const dt = e.dataTransfer;
    const items = dt.items;

    if (items) {
      handleDataTransferItems(items);
    } else {
      handleFiles(dt.files);
    }
  }

  function handleDataTransferItems(items) {
    const files = [];
    for (let i = 0; i < items.length; i++) {
      if (items[i].kind === "file") {
        const file = items[i].getAsFile();
        if (file.type === "application/pdf" || file.name.endsWith(".pdf")) {
          files.push(file);
        }
      }
    }
    if (files.length > 0) {
      selectedFiles[uploaderId] = files;
      updateSelectedInfo(uploaderId, files);
    }
  }

  // File inputs
  const fileInput = document.getElementById(config.fileInputId);
  const folderInput = document.getElementById(config.folderInputId);

  fileInput.addEventListener("change", (e) => {
    selectedFiles[uploaderId] = Array.from(e.target.files);
    updateSelectedInfo(uploaderId, selectedFiles[uploaderId]);
  });

  folderInput.addEventListener("change", (e) => {
    const files = Array.from(e.target.files).filter(f => f.name.endsWith(".pdf"));
    selectedFiles[uploaderId] = files;
    updateSelectedInfo(uploaderId, selectedFiles[uploaderId]);
  });

  // Upload button
  const uploadBtn = document.getElementById(config.uploadBtnId);
  uploadBtn.addEventListener("click", () => startUpload(uploaderId));
}

async function startUpload(uploaderId) {
  const config = UPLOADER_CONFIG[uploaderId];
  const files = selectedFiles[uploaderId] || [];

  if (files.length === 0) {
    showAlert("No files selected", "warning");
    return;
  }

  const formData = new FormData();
  files.forEach(file => formData.append("files", file));

  try {
    updateJobStatus(uploaderId, "uploading", 5, "Uploading files...");

    const response = await fetch(config.endpoint, {
      method: "POST",
      body: formData,
    });

    if (!response.ok) {
      const error = await response.json();
      showAlert(`Upload failed: ${error.detail || "Unknown error"}`, "danger");
      updateJobStatus(uploaderId, "failed", 0, "Upload failed");
      return;
    }

    const data = await response.json();
    currentJobId = data.job_id;

    showAlert(`Upload accepted. Job ID: ${currentJobId}`, "info");
    updateJobStatus(uploaderId, "queued", 10, "Processing started...");

    // Start polling for job status
    pollJobStatus(uploaderId);
  } catch (error) {
    console.error("Upload error:", error);
    showAlert(`Upload error: ${error.message}`, "danger");
    updateJobStatus(uploaderId, "failed", 0, "Upload error");
  }
}

async function pollJobStatus(uploaderId) {
  if (!currentJobId) return;

  const config = UPLOADER_CONFIG[uploaderId];

  const pollInterval = setInterval(async () => {
    try {
      const response = await fetch(`/status/${currentJobId}`);
      if (!response.ok) {
        clearInterval(pollInterval);
        return;
      }

      const job = await response.json();
      const statusDiv = document.getElementById(config.jobStatusId);
      const progressWrap = document.getElementById(config.progressWrapId);

      updateJobStatus(uploaderId, job.status, job.progress, job.message);

      if (job.status === "completed") {
        clearInterval(pollInterval);
        showAlert("Processing completed successfully!", "success");
        populateSummaryTable(job.summary);
        if (job.download) {
          showDownloadLinks({ "gstr3b-structure": job.download });
        }
        // Reset form
        selectedFiles[uploaderId] = null;
        updateSelectedInfo(uploaderId, null);
      } else if (job.status === "failed") {
        clearInterval(pollInterval);
        showAlert(`Processing failed: ${job.message}`, "danger");
        populateSummaryTable(job.summary);
      }
    } catch (error) {
      console.error("Poll error:", error);
      clearInterval(pollInterval);
    }
  }, POLL_INTERVAL);
}

// ============================================================================
// Initialization
// ============================================================================

document.addEventListener("DOMContentLoaded", () => {
  Object.keys(UPLOADER_CONFIG).forEach(uploaderId => {
    setupUploader(uploaderId);
  });
});
