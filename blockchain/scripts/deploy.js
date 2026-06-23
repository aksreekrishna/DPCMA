/**
 * scripts/deploy.js
 * 
 * Deploy CognitiveMemoryLedger to a local Ganache / Hardhat network.
 * Run: npx hardhat run scripts/deploy.js --network ganache
 * 
 * After deployment, copy the printed contract address into
 * your Python .env as:
 *   DPCMA_CONTRACT_ADDRESS=0x...
 */

const { ethers } = require("hardhat");
const fs = require("fs");
const path = require("path");

async function main() {
  const [deployer] = await ethers.getSigners();

  console.log("═══════════════════════════════════════════════════");
  console.log("  DPCMA — CognitiveMemoryLedger Deployment");
  console.log("═══════════════════════════════════════════════════");
  console.log(`  Deployer : ${deployer.address}`);

  const balance = await ethers.provider.getBalance(deployer.address);
  console.log(`  Balance  : ${ethers.formatEther(balance)} ETH`);

  // Deploy
  const Factory = await ethers.getContractFactory("CognitiveMemoryLedger");
  const contract = await Factory.deploy();
  await contract.waitForDeployment();

  const address = await contract.getAddress();
  const network = await ethers.provider.getNetwork();

  console.log(`\n  ✅ Contract deployed!`);
  console.log(`  Address  : ${address}`);
  console.log(`  Network  : ${network.name} (chainId ${network.chainId})`);
  console.log("═══════════════════════════════════════════════════\n");

  // Save deployment info
  const deployInfo = {
    contractAddress: address,
    deployerAddress: deployer.address,
    network:         network.name,
    chainId:         Number(network.chainId),
    deployedAt:      new Date().toISOString(),
    abi:             JSON.parse(
                       fs.readFileSync(
                         path.join(__dirname, "../artifacts/contracts/CognitiveMemoryLedger.sol/CognitiveMemoryLedger.json"),
                         "utf-8"
                       )
                     ).abi,
  };

  const outPath = path.join(__dirname, "../../deployment.json");
  fs.writeFileSync(outPath, JSON.stringify(deployInfo, null, 2));
  console.log(`  Deployment info saved to: ${outPath}`);
  console.log(`\n  Next step: add to your .env file:`);
  console.log(`  DPCMA_CONTRACT_ADDRESS=${address}`);
  console.log(`  WEB3_PROVIDER_URI=http://127.0.0.1:7545\n`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
