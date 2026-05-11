async function performSearch(page = 1) {
    const query = document.getElementById('query').value;
    const fileType = document.getElementById('filterType').value;
    const start = document.getElementById('startDate').value;
    const end = document.getElementById('endDate').value;

    const startTime = start ? new Date(start).getTime() / 1000 : '';
    const endTime = end ? new Date(end).getTime() / 1000 : '';

    let url = `http://127.0.0.1:8000/search?q=${query}&page=${page}`;
    if (fileType) url += `&file_type=${fileType}`;
    if (startTime) url += `&start_date=${startTime}`;
    if (endTime) url += `&end_date=${endTime}`;

    try {
        const response = await fetch(url);
        const data = await response.json();
        displayResults(data, page);
    } catch (error) {
        console.error("Search error:", error);
    }
}

function displayResults(data, currentPage) {
    const resultsDiv = document.getElementById('results');
    const suggestionDiv = document.getElementById('suggestion');
    resultsDiv.innerHTML = '';

    if (data.suggestion) {
        suggestionDiv.innerHTML = `Did you mean: <span class="suggest-link" style="color: blue; cursor: pointer; text-decoration: underline;" onclick="applySuggestion('${data.suggestion}')">${data.suggestion}</span>?`;
    } else {
        suggestionDiv.innerHTML = '';
    }

    if (!data.hits || data.hits.length === 0) {
        resultsDiv.innerHTML = "<p>No results found.</p>";
        return;
    }

    data.hits.forEach(hit => {
        const source = hit._source;
        const snippet = hit.highlight && hit.highlight.content ? hit.highlight.content[0] : (source.content ? source.content.substring(0, 150) + "..." : "No preview available");
        
        resultsDiv.innerHTML += `
            <div class="result-item" style="border-bottom: 1px solid #ccc; padding: 10px;">
                <div class="file-name"><strong>${source.file_name}</strong> <span class="score" style="color: green;">(Score: ${hit._score.toFixed(2)})</span></div>
                <div class="file-meta" style="font-size: 0.8em; color: #666;">Type: ${source.file_type} | Modified: ${new Date(source.modification_date * 1000).toLocaleDateString()}</div>
                <div class="snippet" style="margin-top: 5px;">... ${snippet} ...</div>
            </div>
        `;
    });

    renderPagination(data.total, currentPage);
}
async function updateStats() {
    try {
        const response = await fetch('http://127.0.0.1:8000/stats');
        const stats = await response.json();
        const statsDiv = document.getElementById('stats');
        
        console.log("Stats Data Received:", stats); 

        const totalDocs = stats.total_indexed_documents || 0;

        if (stats.error || totalDocs === 0) {
            document.getElementById('stats').innerHTML = '<p style="color:#888;">No index built yet. Pick formats above and click <strong>Start Indexing</strong>.</p>';
            return;
        }

        const breakdown = stats.breakdown_by_file_type || stats.file_types || [];
        let typeHtml = "No data";
        if (Array.isArray(breakdown)) {
            typeHtml = breakdown.map(b => `<span style="background:#fff; padding:2px 8px; border-radius:12px; margin:0 5px; border:1px solid #ddd;">${b.key}: ${b.doc_count}</span>`).join('');
        }

        const topTerms = stats.top_10_terms || stats.top_terms || [];
        let termsHtml = "No data";
        if (Array.isArray(topTerms)) {
            termsHtml = topTerms.map(t => `<span style="background:#007bff; color:white; padding:2px 8px; border-radius:5px; margin:2px; display:inline-block; font-size:0.8em;">${t.key}</span>`).join(' ');
        }

        statsDiv.innerHTML = `
            <div style="background: #e7f3ff; padding: 20px; border-radius: 10px; margin-top: 15px; border: 1px solid #b3d7ff;">
                <h4 style="margin-top:0; color:#0056b3;"> Index Dashboard</h4>
                <p><strong>Total Files:</strong> ${totalDocs}</p>
                <p><strong>File Types:</strong> ${typeHtml}</p>
                <div style="margin-top:10px;">
                    <strong> Trending Terms:</strong><br>${termsHtml}
                </div>
            </div>
        `;
    } catch (error) {
        console.error("Stats Error:", error);
        document.getElementById('stats').innerHTML = `<p style="color:red;">Failed to load stats. Make sure backend is running.</p>`;
    }
}


async function buildIndex() {
    const btn = document.getElementById('buildBtn');
    const status = document.getElementById('buildStatus');
    const statsDiv = document.getElementById('stats'); 

    const selectedFormats = Array.from(document.querySelectorAll('.format-opt:checked')).map(cb => cb.value);

    btn.disabled = true;
    status.innerText = "Indexing in progress... please wait.";
    statsDiv.style.opacity = "0.5"; 

    const response = await fetch('http://127.0.0.1:8000/build_index', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({formats: selectedFormats})
    });

    if (response.ok) {
        const result = await response.json();
        const byType = Object.entries(result.by_type)
            .map(([k, v]) => `${k}: ${v}`)
            .join(', ');
        status.innerHTML = ` Index built successfully with <strong>${result.total_files} file(s)</strong> indexed — (${byType})`;
        await updateStats();
        statsDiv.style.opacity = "1";
    } else {
        status.innerText = "Error building index.";
        statsDiv.style.opacity = "1";
    }
    btn.disabled = false;
}
function applySuggestion(word) {
    document.getElementById('query').value = word;
    performSearch(1);
}
function renderPagination(total, current) {
    const nav = document.getElementById('pagination');
    const totalPages = Math.ceil(total / 5); 
    
    if (total === 0) {
        nav.innerHTML = ''; 
        return;
    }

    let html = `<span style="margin-right: 15px;">Page <strong>${current}</strong> of <strong>${totalPages}</strong></span>`;
    
    if (current > 1) {
        html += `<button onclick="performSearch(${current - 1})" style="padding: 5px 10px; cursor: pointer;">Prev</button> `;
    }
    
    if (current < totalPages) {
        html += `<button onclick="performSearch(${current + 1})" style="padding: 5px 10px; cursor: pointer;">Next</button>`;
    }
    
    nav.innerHTML = html;
}
window.onload = updateStats;