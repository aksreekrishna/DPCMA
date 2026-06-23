const { expect } = require("chai");
const { ethers }  = require("hardhat");

describe("CognitiveMemoryLedger", function () {
  let contract;
  let owner, agent1, attacker;

  beforeEach(async () => {
    [owner, agent1, attacker] = await ethers.getSigners();
    const Factory = await ethers.getContractFactory("CognitiveMemoryLedger");
    contract = await Factory.deploy();
    await contract.waitForDeployment();
  });

  // ── Deployment ─────────────────────────────────────────────────────────────
  describe("Deployment", () => {
    it("should set deployer as owner", async () => {
      expect(await contract.owner()).to.equal(owner.address);
    });

    it("should create genesis block at index 0", async () => {
      const len = await contract.chainLength();
      expect(len).to.equal(1n);
    });

    it("genesis block should have zero previous hash", async () => {
      const block = await contract.getBlock(0);
      expect(block.previousHash).to.equal(ethers.ZeroHash);
    });

    it("genesis query and response should be 'GENESIS'", async () => {
      const block = await contract.getBlock(0);
      expect(block.query).to.equal("GENESIS");
      expect(block.response).to.equal("GENESIS");
    });
  });

  // ── storeMemory ───────────────────────────────────────────────────────────
  describe("storeMemory", () => {
    it("should add a new block and emit BlockAdded", async () => {
      await expect(
        contract.storeMemory("What is AI?", "Artificial Intelligence is...")
      ).to.emit(contract, "BlockAdded").withArgs(
        1n,
        owner.address,
        expect.anything,  // currentHash
        expect.anything   // timestamp
      );

      const len = await contract.chainLength();
      expect(len).to.equal(2n);
    });

    it("should set correct blockIndex on stored block", async () => {
      await contract.storeMemory("Q1", "A1");
      await contract.storeMemory("Q2", "A2");

      const b1 = await contract.getBlock(1);
      const b2 = await contract.getBlock(2);
      expect(b1.blockIndex).to.equal(1n);
      expect(b2.blockIndex).to.equal(2n);
    });

    it("should store query and response correctly", async () => {
      const q = "What is blockchain?";
      const r = "A distributed ledger technology";
      await contract.storeMemory(q, r);
      const block = await contract.getBlock(1);
      expect(block.query).to.equal(q);
      expect(block.response).to.equal(r);
    });

    it("should link blocks via previousHash", async () => {
      await contract.storeMemory("Q1", "A1");
      await contract.storeMemory("Q2", "A2");

      const b0 = await contract.getBlock(0);
      const b1 = await contract.getBlock(1);
      const b2 = await contract.getBlock(2);

      expect(b1.previousHash).to.equal(b0.currentHash);
      expect(b2.previousHash).to.equal(b1.currentHash);
    });

    it("should revert on empty query", async () => {
      await expect(
        contract.storeMemory("", "A response")
      ).to.be.revertedWithCustomError(contract, "EmptyQuery");
    });

    it("should revert on empty response", async () => {
      await expect(
        contract.storeMemory("A question", "")
      ).to.be.revertedWithCustomError(contract, "EmptyResponse");
    });
  });

  // ── verifyChain ───────────────────────────────────────────────────────────
  describe("verifyChain", () => {
    it("should return valid for fresh chain", async () => {
      await contract.storeMemory("Q1", "A1");
      await contract.storeMemory("Q2", "A2");
      const [valid, firstFail] = await contract.verifyChain();
      expect(valid).to.be.true;
      expect(firstFail).to.equal(-1n);
    });
  });

  // ── verifyBlock ───────────────────────────────────────────────────────────
  describe("verifyBlock", () => {
    it("should validate genesis block", async () => {
      const [hashValid, linkValid] = await contract.verifyBlock(0);
      expect(hashValid).to.be.true;
      expect(linkValid).to.be.true;
    });

    it("should validate a non-genesis block", async () => {
      await contract.storeMemory("Q1", "A1");
      const [hashValid, linkValid] = await contract.verifyBlock(1);
      expect(hashValid).to.be.true;
      expect(linkValid).to.be.true;
    });

    it("should revert for out-of-range index", async () => {
      await expect(
        contract.verifyBlock(99)
      ).to.be.revertedWithCustomError(contract, "BlockOutOfRange");
    });
  });

  // ── latestHash ────────────────────────────────────────────────────────────
  describe("latestHash", () => {
    it("should return genesis hash initially", async () => {
      const genesis = await contract.getBlock(0);
      expect(await contract.latestHash()).to.equal(genesis.currentHash);
    });

    it("should update after adding a block", async () => {
      await contract.storeMemory("Q", "A");
      const b1 = await contract.getBlock(1);
      expect(await contract.latestHash()).to.equal(b1.currentHash);
    });
  });

  // ── getBlockRange ─────────────────────────────────────────────────────────
  describe("getBlockRange", () => {
    it("should return correct range of blocks", async () => {
      await contract.storeMemory("Q1", "A1");
      await contract.storeMemory("Q2", "A2");
      await contract.storeMemory("Q3", "A3");

      const range = await contract.getBlockRange(1, 2);
      expect(range.length).to.equal(2);
      expect(range[0].query).to.equal("Q1");
      expect(range[1].query).to.equal("Q2");
    });
  });

  // ── Whitelist ─────────────────────────────────────────────────────────────
  describe("Whitelist", () => {
    it("should allow owner to authorise an agent", async () => {
      await contract.authoriseAgent(agent1.address);
      await contract.setWhitelistEnabled(true);
      // agent1 should now be able to store
      await expect(
        contract.connect(agent1).storeMemory("From agent", "Agent response")
      ).not.to.be.reverted;
    });

    it("should block unauthorised agent when whitelist is enabled", async () => {
      await contract.setWhitelistEnabled(true);
      await expect(
        contract.connect(attacker).storeMemory("Hack", "Attempt")
      ).to.be.revertedWithCustomError(contract, "NotAuthorised");
    });
  });
});
