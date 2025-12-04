function runAnalysis() {
    const emailCount = document.getElementById('emailCount').value.trim() || '500';

    // Update loading message
    const loadingDiv = document.getElementById('loading');
    if (emailCount.toLowerCase() === 'all') {
        loadingDiv.querySelector('p').textContent = 'Analyzing ALL your emails... This will take a while. Please be patient.';
    } else {
        loadingDiv.querySelector('p').textContent = `Analyzing ${emailCount} emails... This may take a while.`;
    }

    // Hide form and show loading
    document.querySelector('.card').style.display = 'none';
    loadingDiv.style.display = 'block';
    document.getElementById('results').style.display = 'none';
    document.getElementById('error').style.display = 'none';

    // Run analysis
    fetch('/run_analysis', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            max_emails: emailCount
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            // Start polling for progress
            pollProgress(data.session_id);
        } else {
            document.getElementById('loading').style.display = 'none';
            displayError(data.error);
        }
    })
    .catch(error => {
        document.getElementById('loading').style.display = 'none';
        displayError(error.message);
    });
}

function pollProgress(sessionId) {
    const progressInterval = setInterval(() => {
        fetch(`/progress/${sessionId}`)
            .then(response => response.json())
            .then(data => {
                const loadingDiv = document.getElementById('loading');

                if (data.status === 'fetching') {
                    loadingDiv.querySelector('p').textContent = data.message;
                } else if (data.status === 'analyzing') {
                    if (data.total) {
                        const percent = Math.round((data.progress / data.total) * 100);
                        loadingDiv.querySelector('p').textContent = `${data.message} (${percent}%)`;
                    } else {
                        loadingDiv.querySelector('p').textContent = data.message;
                    }
                } else if (data.status === 'complete') {
                    clearInterval(progressInterval);
                    document.getElementById('loading').style.display = 'none';
                    displayResults(data.result);
                } else if (data.status === 'error') {
                    clearInterval(progressInterval);
                    document.getElementById('loading').style.display = 'none';
                    displayError(data.error);
                }
            })
            .catch(error => {
                clearInterval(progressInterval);
                document.getElementById('loading').style.display = 'none';
                displayError(error.message);
            });
    }, 500); // Poll every 500ms
}

function displayResults(data) {
    // Update stats
    document.getElementById('totalCount').textContent = data.total_count.toLocaleString();
    document.getElementById('totalSize').textContent = data.total_size;
    document.getElementById('oldEmailsCount').textContent = data.deletion_candidates.old_emails_count.toLocaleString();
    document.getElementById('largeEmailsCount').textContent = data.deletion_candidates.large_emails_count.toLocaleString();

    // Age Distribution
    const ageDistribution = document.getElementById('ageDistribution');
    ageDistribution.innerHTML = '';
    const ageOrder = ['0-3 months', '3-6 months', '6-12 months', '1+ years'];
    ageOrder.forEach(range => {
        const count = data.age_distribution[range] || 0;
        if (count > 0) {
            const item = document.createElement('div');
            item.className = 'list-item';
            item.innerHTML = `<strong>${range}:</strong> ${count.toLocaleString()} emails`;
            ageDistribution.appendChild(item);
        }
    });

    // Top Senders
    const topSenders = document.getElementById('topSenders');
    topSenders.innerHTML = `
        <table class="table">
            <thead>
                <tr>
                    <th>Sender</th>
                    <th>Count</th>
                    <th>Size</th>
                    <th>Action</th>
                </tr>
            </thead>
            <tbody>
                ${data.top_senders.map((sender, index) => `
                    <tr>
                        <td class="copyable" data-copy-text="${escapeAttr(sender.sender)}" onclick="copyToClipboard(this);" title="Click to copy">${escapeHtml(sender.sender)}</td>
                        <td>${sender.count.toLocaleString()}</td>
                        <td>${sender.size}</td>
                        <td><button class="btn btn-secondary" style="padding: 0.5rem 1rem;" onclick="excludeSenderByIndex(${index})">Exclude</button></td>
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;

    // Store sender data for exclusion
    window.topSendersData = data.top_senders;

    // Load and display excluded senders
    loadExcludedSenders();

    // Large Emails
    const largeEmails = document.getElementById('largeEmails');
    if (data.large_emails.length > 0) {
        largeEmails.innerHTML = `
            <table class="table">
                <thead>
                    <tr>
                        <th>From</th>
                        <th>Subject</th>
                        <th>Size</th>
                        <th>Date</th>
                    </tr>
                </thead>
                <tbody>
                    ${data.large_emails.map(email => `
                        <tr>
                            <td class="copyable" data-copy-text="${escapeAttr(email.from)}" onclick="copyToClipboard(this);" title="Click to copy">${escapeHtml(email.from)}</td>
                            <td class="copyable" data-copy-text="${escapeAttr(email.subject)}" onclick="copyToClipboard(this);" title="Click to copy">${escapeHtml(email.subject)}</td>
                            <td>${email.size}</td>
                            <td>${formatDate(email.date)}</td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;
    } else {
        largeEmails.innerHTML = '<p>No large emails found.</p>';
    }

    // Old Emails
    const oldEmails = document.getElementById('oldEmails');
    if (data.old_emails.length > 0) {
        oldEmails.innerHTML = `
            <table class="table">
                <thead>
                    <tr>
                        <th>From</th>
                        <th>Subject</th>
                        <th>Age</th>
                    </tr>
                </thead>
                <tbody>
                    ${data.old_emails.map(email => `
                        <tr>
                            <td class="copyable" data-copy-text="${escapeAttr(email.from)}" onclick="copyToClipboard(this);" title="Click to copy">${escapeHtml(email.from)}</td>
                            <td class="copyable" data-copy-text="${escapeAttr(email.subject)}" onclick="copyToClipboard(this);" title="Click to copy">${escapeHtml(email.subject)}</td>
                            <td>${formatAge(email.age_days)}</td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;
    } else {
        oldEmails.innerHTML = '<p>No old emails found.</p>';
    }

    // Newsletters
    const newsletters = document.getElementById('newsletters');
    if (data.newsletter_senders && data.newsletter_senders.length > 0) {
        newsletters.innerHTML = `
            <p>Found ${data.newsletters.toLocaleString()} potential newsletters</p>
            <table class="table">
                <thead>
                    <tr>
                        <th>Sender</th>
                        <th>Count</th>
                    </tr>
                </thead>
                <tbody>
                    ${data.newsletter_senders.map(sender => `
                        <tr>
                            <td class="copyable" data-copy-text="${escapeAttr(sender.sender)}" onclick="copyToClipboard(this);" title="Click to copy">${escapeHtml(sender.sender)}</td>
                            <td>${sender.count.toLocaleString()}</td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;
    } else {
        newsletters.innerHTML = '<p>No newsletters detected.</p>';
    }

    // Show results
    document.getElementById('results').style.display = 'block';
}

function displayError(message) {
    document.getElementById('errorMessage').textContent = message;
    document.getElementById('error').style.display = 'block';
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function escapeAttr(text) {
    // Escape for HTML attributes - only escape quotes and special chars
    return text.replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

function formatDate(dateString) {
    if (!dateString || dateString === 'Unknown') return 'Unknown';
    try {
        const date = new Date(dateString);
        // Format as "Day, DD Mon YYYY" (e.g., "Tue, 18 Feb 2025")
        const options = { weekday: 'short', day: '2-digit', month: 'short', year: 'numeric' };
        return date.toLocaleDateString('en-US', options).replace(',', ',');
    } catch (e) {
        return dateString;
    }
}

function formatAge(totalDays) {
    const years = Math.floor(totalDays / 365);
    const remainingDays = totalDays % 365;
    const months = Math.floor(remainingDays / 30);
    const days = remainingDays % 30;

    let parts = [];
    if (years > 0) parts.push(`${years} year${years > 1 ? 's' : ''}`);
    if (months > 0) parts.push(`${months} month${months > 1 ? 's' : ''}`);
    if (days > 0) parts.push(`${days} day${days > 1 ? 's' : ''}`);

    return parts.join(', ');
}

function excludeSender(sender) {
    if (confirm(`Exclude all future emails from "${sender}"?`)) {
        fetch('/excluded_senders', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ sender: sender })
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                alert(`"${sender}" has been excluded from future analyses.`);
                loadExcludedSenders();
            } else {
                alert('Error: ' + data.error);
            }
        })
        .catch(error => {
            alert('Error: ' + error.message);
        });
    }
}

function excludeSenderByIndex(index) {
    const sender = window.topSendersData[index].sender;
    excludeSender(sender);
}

function copyToClipboard(element) {
    let text = element.getAttribute('data-copy-text');

    // Decode HTML entities
    const textarea = document.createElement('textarea');
    textarea.innerHTML = text;
    text = textarea.value;

    navigator.clipboard.writeText(text).then(() => {
        // Show a brief success message
        const originalText = element.textContent;
        element.textContent = 'Copied!';
        element.style.backgroundColor = '#d4edda';
        setTimeout(() => {
            element.textContent = originalText;
            element.style.backgroundColor = '';
        }, 1000);
    }).catch(err => {
        alert('Failed to copy: ' + err);
    });
}

function loadExcludedSenders() {
    fetch('/excluded_senders')
        .then(response => response.json())
        .then(data => {
            const excludedDiv = document.getElementById('excludedSenders');
            if (data.excluded && data.excluded.length > 0) {
                excludedDiv.innerHTML = `
                    <div class="excluded-list">
                        ${data.excluded.map(sender => `
                            <div class="list-item" style="display: flex; justify-content: space-between; align-items: center;">
                                <span>${escapeHtml(sender)}</span>
                                <button class="btn btn-secondary" style="padding: 0.5rem 1rem;" onclick="removeExcludedSender('${escapeHtml(sender).replace(/'/g, "\\'")}')">Remove</button>
                            </div>
                        `).join('')}
                    </div>
                `;
            } else {
                excludedDiv.innerHTML = '<p>No excluded senders yet.</p>';
            }
        })
        .catch(error => {
            console.error('Error loading excluded senders:', error);
        });
}

function removeExcludedSender(sender) {
    if (confirm(`Allow emails from "${sender}" in future analyses?`)) {
        fetch(`/excluded_senders/${encodeURIComponent(sender)}`, {
            method: 'DELETE'
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                alert(`"${sender}" will now appear in future analyses.`);
                loadExcludedSenders();
            } else {
                alert('Error: ' + data.error);
            }
        })
        .catch(error => {
            alert('Error: ' + error.message);
        });
    }
}
