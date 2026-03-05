(function () {
  const summaryBody = document.querySelector('#summaryTable tbody');
  const globalAlert = document.getElementById('globalAlert');

  function setAlert(message, success) {
    globalAlert.classList.remove('d-none', 'alert-success', 'alert-danger');
    globalAlert.classList.add(success ? 'alert-success' : 'alert-danger');
    globalAlert.textContent = message;
  }

  function renderSummary(rows) {
    if (!rows || rows.length === 0) {
      summaryBody.innerHTML = '<tr><td colspan="6" class="text-center text-muted py-4">No uploads processed yet.</td></tr>';
      return;
    }

    summaryBody.innerHTML = rows
      .map((row) => {
        const ok = String(row.status).toLowerCase() === 'success';
        const badgeClass = ok ? 'bg-success-subtle text-success-emphasis' : 'bg-danger-subtle text-danger-emphasis';
        return `
          <tr>
            <td>${row.file_name || '-'}</td>
            <td>${row.gst_type || '-'}</td>
            <td>${row.month || '-'}</td>
            <td>${row.rows_extracted ?? 0}</td>
            <td><span class="badge ${badgeClass}">${row.status || '-'}</span></td>
            <td>${row.message || '-'}</td>
          </tr>
        `;
      })
      .join('');
  }

  function autoDownload(url) {
    if (!url) return;
    const iframe = document.createElement('iframe');
    iframe.style.display = 'none';
    iframe.src = url;
    document.body.appendChild(iframe);
    setTimeout(() => iframe.remove(), 7000);
  }

  function createUploader(cfg) {
    const fileInput = document.getElementById(`fileInput-${cfg.id}`);
    const folderInput = document.getElementById(`folderInput-${cfg.id}`);
    const dropZone = document.getElementById(`dropZone-${cfg.id}`);
    const selectedInfo = document.getElementById(`selectedInfo-${cfg.id}`);
    const uploadBtn = document.getElementById(`uploadBtn-${cfg.id}`);
    const progressWrap = document.getElementById(`progressWrap-${cfg.id}`);
    const progressBar = document.getElementById(`progressBar-${cfg.id}`);
    const jobStatus = document.getElementById(`jobStatus-${cfg.id}`);

    const selectedFiles = new Map();
    let pollTimer = null;

    function fileKey(file) {
      return `${file.name}__${file.size}__${file.lastModified}`;
    }

    function updateProgress(progress) {
      const value = Math.max(0, Math.min(100, Number(progress || 0)));
      progressBar.style.width = `${value}%`;
      progressBar.textContent = `${Math.round(value)}%`;
    }

    function refreshSelection() {
      const count = selectedFiles.size;
      selectedInfo.textContent = count ? `${count} PDF file(s) selected.` : 'No files selected.';
      uploadBtn.disabled = count === 0;
    }

    function addFiles(fileList) {
      for (const file of fileList) {
        if (!file.name.toLowerCase().endsWith('.pdf')) continue;
        selectedFiles.set(fileKey(file), file);
      }
      refreshSelection();
    }

    async function pollJob(jobId) {
      if (pollTimer) {
        clearInterval(pollTimer);
      }

      const doPoll = async () => {
        try {
          const response = await fetch(`/status/${jobId}`);
          if (!response.ok) {
            throw new Error('Unable to fetch job status.');
          }
          const payload = await response.json();
          progressWrap.classList.remove('d-none');
          updateProgress(payload.progress);
          jobStatus.textContent = payload.message || 'Processing...';

          if (payload.status === 'completed') {
            clearInterval(pollTimer);
            pollTimer = null;
            renderSummary(payload.summary || []);
            setAlert('Processing completed', true);
            autoDownload(payload.download);
          } else if (payload.status === 'failed') {
            clearInterval(pollTimer);
            pollTimer = null;
            renderSummary(payload.summary || []);
            setAlert(payload.message || 'Processing failed', false);
          }
        } catch (error) {
          clearInterval(pollTimer);
          pollTimer = null;
          setAlert(error.message || 'Status polling failed', false);
        }
      };

      await doPoll();
      pollTimer = setInterval(doPoll, 2000);
    }

    async function startUpload() {
      if (selectedFiles.size === 0) return;

      const formData = new FormData();
      for (const file of selectedFiles.values()) {
        formData.append('files', file, file.webkitRelativePath || file.name);
      }

      progressWrap.classList.remove('d-none');
      updateProgress(0);
      jobStatus.textContent = 'Uploading files...';

      try {
        const response = await fetch(cfg.endpoint, {
          method: 'POST',
          body: formData,
        });

        const payload = await response.json();
        if (!response.ok) {
          const msg = typeof payload.detail === 'string' ? payload.detail : (payload.detail || 'Upload failed');
          setAlert(msg, false);
          jobStatus.textContent = 'Failed';
          return;
        }

        jobStatus.textContent = 'Job started';
        await pollJob(payload.job_id);
      } catch (error) {
        setAlert(error.message || 'Upload failed', false);
        jobStatus.textContent = 'Failed';
      }
    }

    fileInput.addEventListener('change', (event) => addFiles(event.target.files));
    folderInput.addEventListener('change', (event) => addFiles(event.target.files));
    uploadBtn.addEventListener('click', startUpload);

    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach((eventName) => {
      dropZone.addEventListener(eventName, (event) => {
        event.preventDefault();
        event.stopPropagation();
      });
    });

    ['dragenter', 'dragover'].forEach((eventName) => {
      dropZone.addEventListener(eventName, () => dropZone.classList.add('drag-active'));
    });

    ['dragleave', 'drop'].forEach((eventName) => {
      dropZone.addEventListener(eventName, () => dropZone.classList.remove('drag-active'));
    });

    dropZone.addEventListener('drop', (event) => addFiles(event.dataTransfer.files));
  }

  createUploader({ id: 'gstr1', endpoint: '/upload/gstr1' });
  createUploader({ id: 'gstr3b', endpoint: '/upload/gstr3b' });
})();
