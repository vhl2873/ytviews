(() => {
  const data = window.__ytviewsNetworkLog || [];
  console.log('=== 1DG NETWORK START ===');
  console.log(JSON.stringify(data, null, 2));
  console.log('=== 1DG NETWORK END ===');
  return data;
})();
