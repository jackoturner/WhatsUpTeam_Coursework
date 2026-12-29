// Replaces the product name that nginx sends in the Server response header.
function setServerHeader(r) {
    r.headersOut.Server = 'HAL9000';
}

export default { setServerHeader };
